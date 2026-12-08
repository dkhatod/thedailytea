"""Worker process bootstrap and signal loop (docs/ARCHITECTURE.md §5, §13).

`app.worker` owns the job loop; this module owns only the process entry point:
the env guard, plugin registration, the connection apps and the stop signal.
It is imported lazily by the `worker_main` wrapper, so the two modules do not
form an import cycle.
"""

from __future__ import annotations

import asyncio
import os
import signal
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker

from app import db
from app.config import load_settings
from app.fetch.render import RenderService
from app.services.instance_app import load_provider_apps
from app.worker import (
    HEARTBEAT_INTERVAL_S,
    RUN_WORKER_ENV,
    WORK_POLL_S,
    beat_once_blocking,
    catalog_blocking,
    logger,
    register_plugins,
    work_tick_blocking,
    worker_id,
)


def main() -> None:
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
    lead = timedelta(minutes=settings.ingest_lead_time_minutes)
    secrets_key = settings.secrets_key.get_secret_value()
    render = RenderService()  # the worker's stealth door (ADR-0036); never rendered by the API
    telemetry = None
    directory = settings.performance_dir
    if directory:
        try:
            from app.telemetry import PerformanceRecorder

            telemetry = PerformanceRecorder(Path(directory), worker_id=wid)
            telemetry.start()
        except Exception as exc:
            logger.warning("performance recorder unavailable: %s", type(exc).__name__)
            telemetry = None
    try:
        catalog_blocking(session_factory, loaded)
        last_beat = float("-inf")
        while not stop["flag"]:
            # Look for work every second, so a job someone is waiting on (a
            # "Fetch now", the check of a new source) starts at once; the
            # heartbeat keeps its own, slower beat.
            if time.monotonic() - last_beat >= HEARTBEAT_INTERVAL_S:
                beat_once_blocking(engine, wid)
                last_beat = time.monotonic()
            work_tick_blocking(
                session_factory,
                wid,
                plugins=plugins,
                lead=lead,
                secrets_key=secrets_key,
                render=render,
                # Read per tick: a rotation through the ops command (ADR-0128)
                # applies to the next job, with no restart.
                provider_apps=asyncio.run(load_provider_apps(session_factory, settings)),
                telemetry=telemetry,
            )
            for _ in range(WORK_POLL_S):
                if stop["flag"]:
                    break
                time.sleep(1)
    finally:
        if telemetry is not None:
            try:
                telemetry.close()
            except Exception as exc:
                logger.warning("performance recorder shutdown failed: %s", type(exc).__name__)
        asyncio.run(engine.dispose(), loop_factory=db.event_loop_factory())
    logger.info("worker stopping: id=%s", wid)
