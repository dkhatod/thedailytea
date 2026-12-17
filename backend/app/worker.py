"""Worker entry point (docs/ARCHITECTURE.md §5, §13; TASK-0001-foundation step 9).

Boots, writes a `worker_heartbeat` row, registers the plugin host, then beats
every `HEARTBEAT_INTERVAL_S` seconds. The compose worker command runs
`RUN_WORKER=1 python -m app.worker`.

The env flag is the guard (§13): a stray `python -m app.worker` must not claim
jobs from a run the operator did not mean to start.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import time
import uuid
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app import db
from app.config import Settings
from app.core.connections import ProviderApp
from app.fetch import build_client
from app.fetch.render import RenderService
from app.logging_utils import safe_exception
from app.plugins.host import LoadedPlugin, PluginHost, SkippedPlugin
from app.services.jobs import COMPOSE, INGEST
from app.services.picture_owed import (
    OWED_PER_COMPOSE,
    OWED_PER_INGEST,
    pay_owed_for_paper,
)
from app.services.picture_passes import background_passes, cheap_passes

if TYPE_CHECKING:
    from app.telemetry import PerformanceRecorder

RUN_WORKER_ENV = "RUN_WORKER"
# Matches `Settings.ingest_lead_time_minutes`; `worker_main` passes the setting.
DEFAULT_LEAD = timedelta(minutes=15)
HEARTBEAT_INTERVAL_S = 15
# How often the worker looks for a job to run, in seconds. Short, because people
# wait on some jobs ("Fetch now", the check of a newly added source).
WORK_POLL_S = 1

logger = logging.getLogger("app.worker")


def worker_id() -> str:
    """Stable per-process identity: <hostname>:<pid>."""
    # `socket.gethostname()`, not `os.uname()`: the latter does not exist on
    # Windows, where contributors run the worker natively.
    return f"{socket.gethostname()}:{os.getpid()}"


def register_plugins(
    builtin_dir: Path, plugins_dir: Path | None
) -> tuple[list[LoadedPlugin], list[SkippedPlugin]]:
    """Discover plugins; log loaded and skipped. A skip is logged, never fatal."""
    loaded, skipped = PluginHost(builtin_dir, plugins_dir).discover()
    for plugin in loaded:
        logger.info("plugin loaded: id=%s source=%s", plugin.manifest.id, plugin.source)
    for item in skipped:
        logger.info(
            "plugin skipped: name=%s source=%s reason=%s", item.name, item.source, item.reason
        )
    return loaded, skipped


async def catalog_plugins(session_factory: async_sessionmaker, loaded: list[LoadedPlugin]) -> None:
    """Record the loaded plugins in `plugins`, so the API can build settings
    forms from their config schemas without importing plugin code (§7)."""
    from app.services.plugins import record_loaded_plugins

    async with session_factory() as session:
        await record_loaded_plugins(session, (p.manifest for p in loaded))
        await session.commit()


def catalog_blocking(session_factory: async_sessionmaker, loaded: list[LoadedPlugin]) -> None:
    import asyncio

    asyncio.run(catalog_plugins(session_factory, loaded), loop_factory=db.event_loop_factory())


async def beat_once(engine: AsyncEngine, wid: str) -> None:
    """Write one heartbeat row. Called on boot and on every interval tick.

    The engine is created once by the caller and disposed on exit: building
    and tearing down a connection pool every 15 s beat is pure churn.
    """
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO worker_heartbeat (worker_id, last_beat_at, info)"
                " VALUES (:wid, now(), :info)"
                " ON CONFLICT (worker_id) DO UPDATE SET"
                " last_beat_at = now(), info = EXCLUDED.info"
            ),
            {
                "wid": wid,
                "info": json.dumps({"started_by": os.environ.get(RUN_WORKER_ENV, "")}),
            },
        )


def run_once(settings: Settings, builtin_dir: Path, plugins_dir: Path | None) -> None:
    """One boot cycle: register plugins, write one heartbeat. Testable in isolation."""
    import asyncio

    register_plugins(builtin_dir, plugins_dir)
    engine = db.create_async_engine_from_settings(settings)

    async def _beat_and_close() -> None:
        try:
            await beat_once(engine, worker_id())
        finally:
            await engine.dispose()

    asyncio.run(_beat_and_close(), loop_factory=db.event_loop_factory())


@dataclass(frozen=True)
class _Job:
    id: int
    kind: str
    profile_id: uuid.UUID
    trigger: str
    slot: datetime | None
    # Set on an `ingest` job made by "Fetch now": fetch only this source.
    source_id: uuid.UUID | None = None
    first_edition: bool = False


def refreshes_before_compose(*, trigger: str, first_edition: bool) -> bool:
    """Every manual press fetches before it composes (ADR-0009; docs/user-flows.md §2a).

    "Generate now" waits for the fetch inside the job, so a press on an empty pool
    prints the reader's posts and a press whose fetch fails states that failure on
    the source. `first_edition` does not gate the fetch — it only selects the longer
    refresh budget in `_refresh`. Scheduled composes do not fetch: their ingest job
    ran a lead time earlier. Narrowing this to first editions (2026-12-02) made a
    generate-now press compose the pool as it stood: empty editions, no new posts,
    and a failing source that never stated `failed`/`unreachable`.
    """
    return trigger == "manual"


def _job(job_id: int, kind: str, payload: object) -> _Job:
    """A claimed job's kind and payload: the paper, the trigger, the slot.

    `jobs.payload` is `jsonb`, so psycopg hands it over as a `dict` already; a
    `str` is accepted too, in case a caller or driver returns raw JSON. A
    compose payload without a trigger predates the scheduler: it is manual.
    """
    data = json.loads(payload) if isinstance(payload, (str, bytes)) else payload
    if not isinstance(data, dict):
        raise TypeError("job payload is not an object")
    if kind not in (COMPOSE, INGEST):
        raise ValueError(f"unknown job kind: {kind}")
    trigger = str(data.get("trigger", "manual"))
    if trigger not in ("manual", "schedule", "catchup"):
        raise ValueError(f"unknown trigger: {trigger}")
    slot = data.get("slot")
    return _Job(
        id=job_id,
        kind=kind,
        profile_id=uuid.UUID(data["profile_id"]),
        trigger=trigger,
        slot=datetime.fromisoformat(slot) if isinstance(slot, str) else None,
        source_id=uuid.UUID(data["source_id"]) if "source_id" in data else None,
        first_edition=data.get("first_edition") is True,
    )


async def work_tick(
    session_factory: async_sessionmaker,
    wid: str,
    now: datetime | None = None,
    *,
    plugins: Mapping[str, LoadedPlugin] | None = None,
    http: httpx.AsyncClient | None = None,
    lead: timedelta = DEFAULT_LEAD,
    secrets_key: str | None = None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    telemetry: PerformanceRecorder | None = None,
) -> None:
    """One worker pass: reap stale jobs, schedule due papers, then run one
    claimable job for every user that has one.

    The scheduler (`schedule_due`) turns due papers into an `ingest` job a
    `lead` before the slot and a `compose` job at the slot, and advances
    `next_compose_at` (docs/composition.md §1).

    The claim is committed before the job runs: a crash mid-job leaves a
    `running` row the reaper recovers, never a lost job.

    - `ingest` fetches the paper's sources, skipping ones already fresh.
    - `compose` with `trigger=manual` first fetches the paper's sources
      (`refresh_profile_sources`, bounded by its own deadline), so a manual
      edition includes posts published since the last fetch (ADR-0009). A
      scheduled compose does not fetch and does not wait: its ingest ran a
      lead time earlier.

    A source that fails or runs out of time degrades its own slot; the
    compose still runs. Without `plugins` nothing is fetched. `http` is the
    shared fetch-layer client; one is built for the tick when it is not given.
    `secrets_key` decrypts source secrets for plugins (docs/adr/0014).
    """
    from app.services.job_lifecycle import JobState, transition
    from app.services.jobs import claim_next, finish_job, reap_stale_running
    from app.services.scheduler import schedule_due

    now = now or datetime.now(UTC)
    async with session_factory() as session:
        reaped = await reap_stale_running(session, now=now)
        if reaped:
            logger.info("reaped stale running jobs: %s", reaped)
            await session.commit()
        await schedule_due(session, now=now, lead=lead)
        await session.commit()
        claim_edge = transition(JobState.PENDING, JobState.RUNNING)
        users = await session.execute(
            text(
                "SELECT DISTINCT user_id FROM jobs"  # noqa: S608
                f" WHERE state = {claim_edge.source_literal} AND run_at <= :now"
                " AND user_id IS NOT NULL"
                " ORDER BY user_id"
            ),
            {"now": now},
        )
        for (user_id,) in users.all():
            claim = await claim_next(session, user_id=user_id, worker=wid, now=now)
            if claim is None:
                # claim_next may have repaired exhausted pending jobs.
                await session.commit()
                continue
            job_id = claim.id
            await session.commit()  # the claim is durable before the work starts
            row = (
                await session.execute(
                    text("SELECT kind, payload FROM jobs WHERE id = :id AND user_id = :u"),
                    {"id": job_id, "u": user_id},
                )
            ).one()
            try:
                job = _job(job_id, row.kind, row.payload)
            except (TypeError, ValueError, KeyError):
                logger.warning("job %s has an unparseable payload", job_id)
                finished = await finish_job(
                    session,
                    job_id,
                    ok=False,
                    worker=wid,
                    user_id=user_id,
                    attempt=claim.attempt,
                    now=datetime.now(UTC),
                    error="bad_payload",
                )
                if not finished:
                    logger.warning(
                        "job claim lost", extra={"job_id": job_id, "attempt": claim.attempt}
                    )
                await session.commit()
                continue
            # End the read transaction before the (possibly slow) fetch.
            await session.commit()
            if job.kind == INGEST:
                await _run_ingest(
                    session_factory,
                    session,
                    job,
                    user_id,
                    wid,
                    now,
                    plugins,
                    http,
                    lead,
                    secrets_key,
                    claim.attempt,
                    render,
                    provider_apps,
                    telemetry=telemetry,
                )
            else:
                await _run_compose(
                    session_factory,
                    session,
                    job,
                    user_id,
                    wid,
                    now,
                    plugins,
                    http,
                    lead,
                    secrets_key,
                    claim.attempt,
                    render,
                    provider_apps,
                    telemetry=telemetry,
                )
            await session.commit()


async def _refresh(
    session_factory: async_sessionmaker,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    fresh_since: datetime | None,
    secrets_key: str | None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    *,
    first_edition: bool = False,
    on_source: Callable[[uuid.UUID, int, str], None] | None = None,
    on_stage: Callable[[uuid.UUID, str, int, str], None] | None = None,
    fence: tuple[int, str, int] | None = None,
) -> None:
    from app.services.refresh import (
        DEFAULT_DEADLINE_S,
        FIRST_EDITION_DEADLINE_S,
        refresh_profile_sources,
    )

    if plugins is None:
        return
    async with _fetch_client(http) as client:
        await refresh_profile_sources(
            session_factory,
            user_id=user_id,
            profile_id=profile_id,
            plugins=plugins,
            http=client,
            deadline_s=FIRST_EDITION_DEADLINE_S if first_edition else DEFAULT_DEADLINE_S,
            # A first edition waits for every source, so it must state no grace period: the
            # grace ends the wait just after the FASTEST source lands, which is what printed a
            # one-story paper with an empty frame on a fresh account (2026-12-02).
            settle_after_s=None,
            fresh_since=fresh_since,
            secrets_key=secrets_key,
            render=render.render if render else None,
            provider_apps=provider_apps,
            on_source=on_source,
            on_stage=on_stage,
            fence=fence,
        )


async def _fetch_one(
    session_factory: async_sessionmaker,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    secrets_key: str | None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    fence: tuple[int, str, int] | None = None,
) -> None:
    """Fetch one source now ("Fetch now"). It writes a run row and health; no edition."""
    from app.services.ingest import run_ingest

    if plugins is None:
        return
    async with _fetch_client(http) as client, session_factory() as session:
        try:
            await run_ingest(
                session,
                user_id=user_id,
                source_id=source_id,
                plugins=plugins,
                http=client,
                secrets_key=secrets_key,
                render=render.render if render else None,
                provider_apps=provider_apps,
                fence=fence,
            )
            await session.commit()
        except Exception as exc:  # a database error on this source stays here
            await session.rollback()
            logger.warning("fetch source=%s error=%s", source_id, type(exc).__name__)


async def _run_ingest(
    session_factory: async_sessionmaker,
    session: AsyncSession,
    job: _Job,
    user_id: uuid.UUID,
    wid: str,
    now: datetime,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    lead: timedelta,
    secrets_key: str | None,
    attempt: int,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    telemetry: PerformanceRecorder | None = None,
) -> None:
    from app.services.jobs import finish_job

    # Never raises for a source failure: each source records its own run.
    if job.source_id is not None:
        await _fetch_one(
            session_factory,
            user_id,
            job.source_id,
            plugins,
            http,
            secrets_key,
            render,
            provider_apps,
            fence=(job.id, wid, attempt),
        )
    else:
        await _refresh(
            session_factory,
            user_id,
            job.profile_id,
            plugins,
            http,
            now - lead,
            secrets_key,
            render,
            provider_apps,
            fence=(job.id, wid, attempt),
        )
    # Off the reader's path: a scheduled ingest just fed new versions into the debt, so pay a
    # bounded slice of them where no reader is waiting (ADR-0136). `pay_owed_for_paper` never
    # raises for one picture, so this cannot fail the ingest.
    if job.trigger == "schedule":
        stage = time.monotonic()
        # The tick's own fetch client when one was handed in, else a fresh one: the pass pays a
        # slice of the debt into the address-keyed store, so it needs a client even when the
        # refresh beside it built and closed its own (measured 2026-12-17: the pass was handed
        # `http=None` and returned before reading a single picture).
        async with _fetch_client(http) as client:
            await pay_owed_for_paper(
                session,
                user_id=user_id,
                http=client,
                limit=OWED_PER_INGEST,
                passes=background_passes(limit=OWED_PER_INGEST),
            )
        if telemetry is not None:
            try:
                telemetry.span(
                    str(job.id), "pictures", round((time.monotonic() - stage) * 1000), "ok"
                )
            except Exception:  # telemetry must never affect the edition
                logger.warning("performance recording failed")
    finished = await finish_job(
        session,
        job.id,
        ok=True,
        worker=wid,
        user_id=user_id,
        attempt=attempt,
        now=datetime.now(UTC),
    )
    if not finished:
        logger.warning("job claim lost", extra={"job_id": job.id, "attempt": attempt})


async def _run_compose(
    session_factory: async_sessionmaker,
    session: AsyncSession,
    job: _Job,
    user_id: uuid.UUID,
    wid: str,
    now: datetime,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    lead: timedelta,
    secrets_key: str | None,
    attempt: int,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    *,
    telemetry: PerformanceRecorder | None = None,
) -> None:
    from app.services.compose import ComposeService
    from app.services.job_failures import failure_code, failure_result
    from app.services.jobs import finish_job
    from app.services.scheduler import effective_trigger

    started = time.monotonic()
    # Every manual press fetches first (ADR-0009; docs/user-flows.md §2a): "generate now"
    # waits for the fetch inside the job. A scheduled compose does not fetch — its ingest
    # job ran a lead time earlier. `first_edition` only picks the refresh budget in `_refresh`.
    refreshing = refreshes_before_compose(trigger=job.trigger, first_edition=job.first_edition)
    stage = "refresh" if refreshing else "compose"
    stage_started = started

    def record(name: str, since: float, outcome: str) -> None:
        if telemetry is not None:
            try:
                telemetry.span(str(job.id), name, round((time.monotonic() - since) * 1000), outcome)
            except Exception as exc:  # Telemetry must never affect the edition.
                logger.warning("performance recording failed: %s", type(exc).__name__)

    def record_source(source_id: uuid.UUID, duration_ms: int, outcome: str) -> None:
        if telemetry is not None:
            telemetry.span(str(job.id), "source", duration_ms, outcome, source_id=str(source_id))

    def record_source_stage(
        source_id: uuid.UUID, stage: str, duration_ms: int, outcome: str
    ) -> None:
        if telemetry is not None:
            telemetry.span(str(job.id), stage, duration_ms, outcome, source_id=str(source_id))

    logger.info(
        "compose job started",
        extra={"job_id": job.id, "job_kind": job.kind, "stage": stage, "outcome": "started"},
    )
    try:
        if refreshing:
            await _refresh(
                session_factory,
                user_id,
                job.profile_id,
                plugins,
                http,
                None,
                secrets_key,
                render,
                provider_apps,
                first_edition=job.first_edition,
                on_source=record_source if telemetry is not None else None,
                on_stage=record_source_stage if telemetry is not None else None,
                fence=(job.id, wid, attempt),
            )
            record("refresh", stage_started, "ok")
        if job.first_edition:
            stage = "pictures"
            stage_started = time.monotonic()
            # A first edition is the one compose on the reader's path with an empty pool, so it
            # pays a bounded slice (ADR-0136). The reader waits, so the slice spends the cheap
            # facts only — decode at the picture's own size, measure, text, subject mask — and
            # leaves the matting cut-out and the enlargement to the background pass. A repeat
            # compose measures nothing: the store is warm from the background pass that ran a
            # lead before it (ADR-0127).
            async with _fetch_client(http) as client:
                await pay_owed_for_paper(
                    session,
                    user_id=user_id,
                    http=client,
                    passes=cheap_passes(limit=OWED_PER_COMPOSE),
                )
            record("pictures", stage_started, "ok")
        stage = "compose"
        stage_started = time.monotonic()
        trigger = effective_trigger(job.trigger, slot=job.slot, now=now, lead=lead)
        # The job id is the publication act's retry identity (slice C): if
        # this process dies after the edition commits but before the job is
        # finished, the reaped rerun of the same job returns the prior
        # edition instead of printing a second issue.
        edition_id = await ComposeService(session).compose(
            job.profile_id, now=now, trigger=trigger, request_key=f"job:{job.id}"
        )
        record("compose", stage_started, "ok")
        stage = "persist"
        stage_started = time.monotonic()
        await session.commit()
        finished = await finish_job(
            session,
            job.id,
            ok=True,
            worker=wid,
            user_id=user_id,
            attempt=attempt,
            now=datetime.now(UTC),
            result={"edition_id": str(edition_id)},
        )
        if not finished:
            record("persist", stage_started, "failed")
            record("job", started, "failed")
            logger.warning("job claim lost", extra={"job_id": job.id, "attempt": attempt})
            return
        record("persist", stage_started, "ok")
        record("job", started, "ok")
        logger.info(
            "compose job succeeded",
            extra={
                "job_id": job.id,
                "job_kind": job.kind,
                "stage": "compose",
                "outcome": "succeeded",
                "duration_ms": round((time.monotonic() - started) * 1000),
            },
        )
    except Exception as exc:
        record(stage, stage_started, "failed")
        record("job", started, "failed")
        # Do not attach exc_info: other handlers may print raw exception text.
        logger.error(
            "compose job failed",
            extra={
                "job_id": job.id,
                "job_kind": job.kind,
                "stage": stage,
                "outcome": "failed",
                "duration_ms": round((time.monotonic() - started) * 1000),
                "exception": safe_exception(exc),
            },
        )
        await session.rollback()
        finished = await finish_job(
            session,
            job.id,
            ok=False,
            worker=wid,
            user_id=user_id,
            attempt=attempt,
            now=datetime.now(UTC),
            error=failure_code(exc),
            result=failure_result(exc),
        )
        if not finished:
            logger.warning("job claim lost", extra={"job_id": job.id, "attempt": attempt})


@asynccontextmanager
async def _fetch_client(http: httpx.AsyncClient | None) -> AsyncIterator[httpx.AsyncClient]:
    """The caller's client, or a fresh fetch-layer client closed afterwards."""
    if http is not None:
        yield http
        return
    async with build_client() as client:
        yield client


def work_tick_blocking(
    session_factory: async_sessionmaker,
    wid: str,
    now: datetime | None = None,
    *,
    plugins: Mapping[str, LoadedPlugin] | None = None,
    lead: timedelta = DEFAULT_LEAD,
    secrets_key: str | None = None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    telemetry: PerformanceRecorder | None = None,
) -> None:
    import asyncio

    asyncio.run(
        work_tick(
            session_factory,
            wid,
            now=now,
            plugins=plugins,
            lead=lead,
            secrets_key=secrets_key,
            render=render,
            provider_apps=provider_apps,
            telemetry=telemetry,
        ),
        loop_factory=db.event_loop_factory(),
    )


def beat_once_blocking(engine: AsyncEngine, wid: str) -> None:
    import asyncio

    asyncio.run(beat_once(engine, wid), loop_factory=db.event_loop_factory())


def worker_main() -> None:
    """Start the worker; the bootstrap and signal loop live in `app.worker_cli`."""
    from app.worker_cli import main

    main()


if __name__ == "__main__":
    worker_main()
