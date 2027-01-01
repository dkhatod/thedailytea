"""Worker entry point (docs/ARCHITECTURE.md §5, §13; TASK-0001-foundation step 9).

Boots, writes a `worker_heartbeat` row, registers the plugin host, then beats
every `HEARTBEAT_INTERVAL_S` seconds. The compose worker command runs
`RUN_WORKER=1 python -m app.worker`.

The env flag is the guard (§13): a stray `python -m app.worker` must not claim
jobs from a run the operator did not mean to start.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import db
from app.core.connections import ProviderApp
from app.core.scheduler_policy import DEFAULT_POLICY, SchedulerPolicy
from app.fetch.render import RenderService
from app.logging_utils import safe_exception
from app.plugins.host import LoadedPlugin
from app.services.clock import resolve_now
from app.services.compose_job import publish_composed
from app.services.job_claims import CLAIM_BATCH_LIMIT, CLAIM_PER_USER_LIMIT
from app.services.picture_owed import pay_background as pay_background
from app.services.picture_owed import pay_first_edition
from app.services.worker_helpers import pool_is_empty
from app.services.worker_refresh import _fetch_one as _fetch_one
from app.services.worker_refresh import _refresh, refreshes_before_compose
from app.worker_boot import (
    RUN_WORKER_ENV,
    beat_once,
    beat_once_blocking,
    catalog_blocking,
    catalog_plugins,
    register_plugins,
    worker_id,
)
from app.worker_ingest import _run_ingest as _run_ingest
from app.worker_jobs import _dating as _dating
from app.worker_jobs import _Job as _Job
from app.worker_jobs import _job as _job
from app.worker_telemetry import JobTelemetry

if TYPE_CHECKING:
    from app.telemetry import PerformanceRecorder

HEARTBEAT_INTERVAL_S = 15
# How often the worker looks for a job to run, in seconds. Short, because people
# wait on some jobs ("Fetch now", the check of a newly added source).
WORK_POLL_S = 1
MAX_JOBS_PER_TICK = 32

logger = logging.getLogger("app.worker")

__all__ = [
    "HEARTBEAT_INTERVAL_S",
    "MAX_JOBS_PER_TICK",
    "RUN_WORKER_ENV",
    "WORK_POLL_S",
    "_run_compose",
    "_run_ingest",
    "beat_once",
    "beat_once_blocking",
    "catalog_blocking",
    "catalog_plugins",
    "logger",
    "register_plugins",
    "work_tick",
    "work_tick_blocking",
    "worker_id",
    "worker_main",
]


async def work_tick(
    session_factory: async_sessionmaker,
    wid: str,
    now: datetime | None = None,
    *,
    plugins: Mapping[str, LoadedPlugin] | None = None,
    http: httpx.AsyncClient | None = None,
    policy: SchedulerPolicy = DEFAULT_POLICY,
    secrets_key: str | None = None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    telemetry: PerformanceRecorder | None = None,
    max_jobs: int = CLAIM_BATCH_LIMIT,
    max_per_user: int = CLAIM_PER_USER_LIMIT,
    max_claims: int = MAX_JOBS_PER_TICK,
    should_stop: Callable[[], bool] | None = None,
) -> None:
    """One worker pass: reap stale jobs, schedule due papers, then serve each due user at
    most once in fair bounded concurrent batches, each job on its own session.

    The scheduler (`schedule_due`) turns due papers into an `ingest` job a
    `lead` before the slot and a `compose` job at the slot, and advances
    `next_compose_at` (docs/composition-engine.md §1).

    The claim is committed before the job runs: a crash mid-job leaves a
    `running` row the reaper recovers, never a lost job. No user can hold more
    than `max_per_user` running jobs, so one reader's burst cannot starve another.

    - `ingest` fetches the paper's sources, skipping ones already fresh.
    - `compose` with `trigger=manual` refreshes before composing only when the
      paper's pool is empty (an empty edition must never print) or it is a first
      edition (ADR-0009 am. 01); a non-empty pool composes as it stands and queues
      a background `ingest` job to finish the refresh. A scheduled compose does
      not fetch: its ingest ran a lead time earlier.

    A source that fails or runs out of time degrades its own slot; the
    compose still runs. Without `plugins` nothing is fetched. `http` is the
    shared fetch-layer client; one is built for the tick when it is not given.
    `secrets_key` decrypts source secrets for plugins (docs/plugins.md).
    """
    import asyncio

    from app.services.job_claims import claim_batch
    from app.services.jobs import reap_stale_running
    from app.services.scheduler import schedule_due
    from app.worker_turn import execute_claim

    if max_jobs < 1 or max_claims < 1 or max_per_user < 1:
        raise ValueError("worker batch, claim and per-user limits must be positive")
    if should_stop is not None and should_stop():
        return
    now = resolve_now(now)
    async with session_factory() as session:
        reaped = await reap_stale_running(session, now=now)
        if reaped:
            logger.info("reaped stale running jobs: %s", reaped)
            await session.commit()
        await schedule_due(session, now=now, policy=policy)
        await session.commit()
    served: set[uuid.UUID] = set()
    claimed = 0
    while claimed < max_claims:
        if should_stop is not None and should_stop():
            return
        batch_limit = min(max_jobs, max_claims - claimed)
        async with session_factory() as session:
            claims = await claim_batch(
                session,
                worker=wid,
                now=now,
                limit=batch_limit,
                per_user_limit=max_per_user,
                exclude_users=served,
            )
            await session.commit()
        if not claims:
            return
        claimed += len(claims)
        served.update(claim.user_id for claim in claims if claim.user_id is not None)
        results = await asyncio.gather(
            *(
                execute_claim(
                    session_factory,
                    claim,
                    wid,
                    now,
                    plugins=plugins,
                    http=http,
                    policy=policy,
                    secrets_key=secrets_key,
                    render=render,
                    provider_apps=provider_apps,
                    telemetry=telemetry,
                )
                for claim in claims
            ),
            return_exceptions=True,
        )
        for claim, result in zip(claims, results, strict=True):
            if isinstance(result, BaseException):
                logger.error(
                    "job execution failed",
                    extra={
                        "job_id": claim.id,
                        "attempt": claim.attempt,
                        "exception": safe_exception(result),
                    },
                )
        if len(claims) < batch_limit:
            return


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
    policy: SchedulerPolicy | None = None,
) -> None:
    from app.services.job_failures import failure_error
    from app.services.jobs import finish_job

    started = time.monotonic()
    # Every manual press fetches first (ADR-0009; docs/user-flows.md §2a): "generate now"
    # waits for the fetch inside the job. A scheduled compose does not fetch — its ingest
    # job ran a lead time earlier. `first_edition` only picks the refresh budget in `_refresh`.
    pool_empty = await pool_is_empty(session, profile_id=job.profile_id, user_id=user_id)
    refreshing = refreshes_before_compose(
        trigger=job.trigger, first_edition=job.first_edition, pool_empty=pool_empty
    )
    stage = "refresh" if refreshing else "compose"
    stage_started = started
    rec = JobTelemetry(telemetry, job.id)

    logger.info(
        "compose job started",
        extra={"job_id": job.id, "job_kind": job.kind, "stage": stage, "outcome": "started"},
    )
    try:
        if refreshing:
            await session.commit()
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
                on_source=rec.source,
                on_stage=rec.source_stage,
                fence=(job.id, wid, attempt),
            )
            rec.stage("refresh", stage_started, "ok")
        if job.first_edition:
            stage = "pictures"
            stage_started = time.monotonic()
            # A first edition is the one compose on the reader's path with an empty pool, so it
            # pays a bounded slice (ADR-0136). A repeat compose measures nothing: the store is
            # warm from the background pass that ran a lead before it (ADR-0127).
            await pay_first_edition(session, user_id=user_id, http=http)
            rec.stage("pictures", stage_started, "ok")
        stage = "compose"
        stage_started = time.monotonic()
        trigger = (policy or SchedulerPolicy(lead=lead)).effective_trigger(
            job.trigger, slot=job.slot, now=now
        )
        # The job id is the publication act's retry identity (slice C): if
        # this process dies after the edition commits but before the job is
        # finished, the reaped rerun of the same job returns the prior
        # edition instead of printing a second issue.
        edition_id = await publish_composed(
            session,
            job=job,
            user_id=user_id,
            wid=wid,
            attempt=attempt,
            now=now,
            trigger=trigger,
            http=http,
            rec=rec,
            refreshing=refreshing,
            session_factory=session_factory,
        )
        rec.stage("compose", stage_started, "ok")
        rec.totals("ok")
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
            now=now,
            result={"edition_id": str(edition_id)},
        )
        if not finished:
            rec.stage("persist", stage_started, "failed")
            rec.stage("job", started, "failed")
            logger.warning("job claim lost", extra={"job_id": job.id, "attempt": attempt})
            return
        rec.stage("persist", stage_started, "ok")
        rec.stage("job", started, "ok")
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
        if stage == "compose":
            rec.totals("failed")
        rec.stage(stage, stage_started, "failed")
        rec.stage("job", started, "failed")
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
            now=now,
            error=failure_error(exc),
        )
        if not finished:
            logger.warning("job claim lost", extra={"job_id": job.id, "attempt": attempt})


def work_tick_blocking(
    session_factory: async_sessionmaker,
    wid: str,
    now: datetime | None = None,
    *,
    plugins: Mapping[str, LoadedPlugin] | None = None,
    policy: SchedulerPolicy = DEFAULT_POLICY,
    secrets_key: str | None = None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    telemetry: PerformanceRecorder | None = None,
    max_jobs: int = CLAIM_BATCH_LIMIT,
    max_per_user: int = CLAIM_PER_USER_LIMIT,
    max_claims: int = MAX_JOBS_PER_TICK,
    should_stop: Callable[[], bool] | None = None,
) -> None:
    import asyncio

    asyncio.run(
        work_tick(
            session_factory,
            wid,
            now=now,
            plugins=plugins,
            policy=policy,
            secrets_key=secrets_key,
            render=render,
            provider_apps=provider_apps,
            telemetry=telemetry,
            max_jobs=max_jobs,
            max_per_user=max_per_user,
            max_claims=max_claims,
            should_stop=should_stop,
        ),
        loop_factory=db.event_loop_factory(),
    )


def worker_main() -> None:
    """Start the worker; the bootstrap and signal loop live in `app.worker_cli`."""
    from app.worker_cli import main

    main()


if __name__ == "__main__":
    worker_main()
