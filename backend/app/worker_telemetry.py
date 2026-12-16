"""Worker-side telemetry adapters: bound callbacks that never affect a job.

One `JobTelemetry` binds a recorder to a job id. Its methods are the callbacks
the ingest and compose paths pass to `run_ingest`, `_refresh` and
`refresh_profile_sources`; with no recorder every method is a no-op, so a
caller never branches on whether telemetry is on.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.telemetry import PerformanceRecorder

logger = logging.getLogger("app.worker")


class JobTelemetry:
    """Best-effort spans for one job; errors are logged, never raised."""

    def __init__(self, recorder: PerformanceRecorder | None, job_id: int) -> None:
        self._recorder = recorder
        self._job_id = str(job_id)

    def stage(self, name: str, since: float, outcome: str) -> None:
        self._span(name, round((time.monotonic() - since) * 1000), outcome)

    def source(self, source_id: uuid.UUID, duration_ms: int, outcome: str) -> None:
        self._span("source", duration_ms, outcome, source_id=str(source_id))

    def source_stage(
        self, source_id: uuid.UUID, stage: str, duration_ms: int, outcome: str
    ) -> None:
        self._span(stage, duration_ms, outcome, source_id=str(source_id))

    def _span(
        self,
        stage: str,
        duration_ms: int,
        outcome: str,
        *,
        source_id: str | None = None,
    ) -> None:
        if self._recorder is None:
            return
        try:
            self._recorder.span(
                self._job_id, stage, duration_ms, outcome, source_id=source_id
            )
        except Exception as exc:  # Telemetry must never affect the edition.
            logger.warning("performance recording failed: %s", type(exc).__name__)
