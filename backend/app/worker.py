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
import time
from pathlib import Path

from sqlalchemy import text

from app import db
from app.config import Settings, load_settings
from app.plugins.host import LoadedPlugin, PluginHost, SkippedPlugin

RUN_WORKER_ENV = "RUN_WORKER"
HEARTBEAT_INTERVAL_S = 15

logger = logging.getLogger("app.worker")


def worker_id() -> str:
    """Stable per-process identity: <hostname>:<pid>."""
    return f"{os.uname().nodename}:{os.getpid()}"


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


async def beat_once(settings: Settings, wid: str) -> None:
    """Write one heartbeat row. Called on boot and on every interval tick."""
    engine = db.create_async_engine_from_settings(settings)
    try:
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
    finally:
        await engine.dispose()


def run_once(settings: Settings, builtin_dir: Path, plugins_dir: Path | None) -> None:
    """One boot cycle: register plugins, write one heartbeat. Testable in isolation."""
    register_plugins(builtin_dir, plugins_dir)
    beat_once_blocking(settings, worker_id())


def beat_once_blocking(settings: Settings, wid: str) -> None:
    import asyncio

    asyncio.run(beat_once(settings, wid))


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
    builtin_dir = Path(__file__).resolve().parents[3] / "plugins"
    plugins_dir = settings.plugins_dir
    logger.info("worker booting: id=%s", wid)
    register_plugins(builtin_dir, plugins_dir)

    stop = {"flag": False}

    def _handle_signal(signum: int, frame: object) -> None:
        stop["flag"] = True

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    while not stop["flag"]:
        beat_once_blocking(settings, wid)
        for _ in range(HEARTBEAT_INTERVAL_S):
            if stop["flag"]:
                break
            time.sleep(1)
    logger.info("worker stopping: id=%s", wid)


if __name__ == "__main__":
    worker_main()
