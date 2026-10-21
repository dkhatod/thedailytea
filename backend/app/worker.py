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
import signal
import socket
import time
import uuid
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app import db
from app.config import Settings, load_settings
from app.fetch import build_client
from app.plugins.host import LoadedPlugin, PluginHost, SkippedPlugin

RUN_WORKER_ENV = "RUN_WORKER"
HEARTBEAT_INTERVAL_S = 15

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


def _job_profile_id(payload: object) -> uuid.UUID:
    """The paper a compose job is for.

    `jobs.payload` is `jsonb`, so psycopg hands it over as a `dict` already; a
    `str` is accepted too, in case a caller or driver returns raw JSON.
    """
    data = json.loads(payload) if isinstance(payload, (str, bytes)) else payload
    if not isinstance(data, dict):
        raise TypeError("job payload is not an object")
    return uuid.UUID(data["profile_id"])


async def work_tick(
    session_factory: async_sessionmaker,
    wid: str,
    now: datetime | None = None,
    *,
    plugins: Mapping[str, LoadedPlugin] | None = None,
    http: httpx.AsyncClient | None = None,
    secrets_key: str | None = None,
) -> None:
    """One claim loop pass: reap stale running jobs, then run every claimable
    compose job for every user that has one.

    The claim is committed before the job runs: a crash mid-compose then
    leaves a `running` row the reaper recovers, never a lost job.

    With `plugins`, each compose first fetches the paper's sources
    (`refresh_profile_sources`, bounded by its own deadline), so a manual
    edition includes posts published since the last fetch (ADR-0009). A source
    that fails or runs out of time degrades its own slot; the compose still
    runs. `http` is the shared fetch-layer client; one is built for the tick
    when it is not given. `secrets_key` decrypts source secrets for plugins.
    """
    from app.services.compose import ComposeService
    from app.services.jobs import claim_next, finish_job, reap_stale_running
    from app.services.refresh import refresh_profile_sources

    now = now or datetime.now(UTC)
    async with session_factory() as session:
        reaped = await reap_stale_running(session, now=now)
        if reaped:
            logger.info("reaped stale running jobs: %s", reaped)
            await session.commit()
        users = await session.execute(
            text(
                "SELECT DISTINCT user_id FROM jobs"
                " WHERE state = 'pending' AND run_at <= :now AND user_id IS NOT NULL"
                " ORDER BY user_id"
            ),
            {"now": now},
        )
        for (user_id,) in users.all():
            job_id = await claim_next(session, user_id=user_id, worker=wid, now=now)
            if job_id is None:
                continue
            await session.commit()  # the claim is durable before the work starts
            payload = await session.scalar(
                text("SELECT payload FROM jobs WHERE id = :id"), {"id": job_id}
            )
            try:
                profile_id = _job_profile_id(payload)
            except (TypeError, ValueError, KeyError):
                logger.warning("job %s has an unparseable payload", job_id)
                await finish_job(
                    session,
                    job_id,
                    ok=False,
                    worker=wid,
                    now=datetime.now(UTC),
                    error="bad_payload",
                )
                await session.commit()
                continue
            # End the read transaction before the (possibly slow) fetch.
            await session.commit()
            if plugins is not None:
                async with _fetch_client(http) as client:
                    await refresh_profile_sources(
                        session_factory,
                        user_id=user_id,
                        profile_id=profile_id,
                        plugins=plugins,
                        http=client,
                        secrets_key=secrets_key,
                    )
            try:
                edition_id = await ComposeService(session).compose(
                    profile_id, now=now, trigger="manual"
                )
                await session.commit()
                await finish_job(
                    session,
                    job_id,
                    ok=True,
                    worker=wid,
                    now=datetime.now(UTC),
                    result={"edition_id": str(edition_id)},
                )
            except Exception:
                # Error code only, never prose (§13: no content logging).
                logger.exception("compose job %s failed", job_id)
                await session.rollback()
                await finish_job(
                    session,
                    job_id,
                    ok=False,
                    worker=wid,
                    now=datetime.now(UTC),
                    error="compose_failed",
                )
            await session.commit()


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
    secrets_key: str | None = None,
) -> None:
    import asyncio

    asyncio.run(
        work_tick(session_factory, wid, now=now, plugins=plugins, secrets_key=secrets_key),
        loop_factory=db.event_loop_factory(),
    )


def beat_once_blocking(engine: AsyncEngine, wid: str) -> None:
    import asyncio

    asyncio.run(beat_once(engine, wid), loop_factory=db.event_loop_factory())


def worker_main() -> None:
    if os.environ.get(RUN_WORKER_ENV) != "1":
        raise SystemExit(
            f"worker refused to start: set {RUN_WORKER_ENV}=1 (§13: a stray worker"
            " must not claim jobs from a run you did not mean to start)"
        )
    settings = load_settings()
    from app.main import setup_logging

    setup_logging()
    wid = worker_id()
    # backend/app/worker.py -> parents[2] is the repository (or /app) root.
    builtin_dir = Path(__file__).resolve().parents[2] / "plugins"
    plugins_dir = settings.plugins_dir
    logger.info("worker booting: id=%s", wid)
    loaded, _ = register_plugins(builtin_dir, plugins_dir)
    plugins = {p.manifest.id: p for p in loaded}
    engine = db.create_async_engine_from_settings(settings)

    stop = {"flag": False}

    def _handle_signal(signum: int, frame: object) -> None:
        stop["flag"] = True

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    secrets_key = settings.secrets_key.get_secret_value()
    try:
        catalog_blocking(session_factory, loaded)
        while not stop["flag"]:
            beat_once_blocking(engine, wid)
            work_tick_blocking(session_factory, wid, plugins=plugins, secrets_key=secrets_key)
            for _ in range(HEARTBEAT_INTERVAL_S):
                if stop["flag"]:
                    break
                time.sleep(1)
    finally:
        import asyncio

        asyncio.run(engine.dispose(), loop_factory=db.event_loop_factory())
    logger.info("worker stopping: id=%s", wid)


if __name__ == "__main__":
    worker_main()
