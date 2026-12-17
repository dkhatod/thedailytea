"""Worker process plumbing: identity, plugin registration, heartbeats and one boot cycle.

Split out of `worker.py` (which sat at its recorded budget) so the job loop keeps one
job per module: `worker.py` owns claiming and running jobs, this owns the process-level
steps around it. `worker.py` re-exports these names; `worker_cli` and tests keep
importing them from there.
"""

from __future__ import annotations

import json
import logging
import os
import socket
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app import db
from app.config import Settings
from app.plugins.host import LoadedPlugin, PluginHost, SkippedPlugin

logger = logging.getLogger("app.worker")

RUN_WORKER_ENV = "RUN_WORKER"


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


def beat_once_blocking(engine: AsyncEngine, wid: str) -> None:
    import asyncio

    asyncio.run(beat_once(engine, wid), loop_factory=db.event_loop_factory())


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
