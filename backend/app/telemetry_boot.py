"""Start the worker's telemetry recorder from settings; best-effort, never fatal.

The master switch (`telemetry`) and a non-empty `telemetry_dir` enable it;
telemetry off means no directory, no thread and no socket. One owner for the
worker bootstrap so `worker_cli.py` stays only a process entry point.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.telemetry import PerformanceRecorder

logger = logging.getLogger("app.worker")


def start_worker_recorder(settings: Any, *, worker_id: str) -> PerformanceRecorder | None:
    """The recorder for this worker process, or None when off/unavailable."""
    if not (getattr(settings, "telemetry", True) and str(settings.telemetry_dir).strip()):
        return None
    try:
        from app.telemetry import PerformanceRecorder

        recorder = PerformanceRecorder(
            Path(settings.telemetry_dir),
            worker_id=worker_id,
            kinds=getattr(settings, "telemetry_kinds", ""),
        )
        recorder.start()
        return recorder
    except Exception as exc:  # telemetry must never stop the worker booting
        logger.warning("performance recorder unavailable: %s", type(exc).__name__)
        return None
