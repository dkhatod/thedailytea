"""Worker-side per-source telemetry callbacks, bound to one job's recorder.

Split from `worker_telemetry.py` so per-source `on_source`/`on_stage` rows and the compose
job's rows have their own small owner; with no recorder the callbacks are `None`, as `sink`.
"""

from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.telemetry import PerformanceRecorder

logger = logging.getLogger("app.worker")


class SourceSpans:
    """Best-effort per-source spans for one job; errors are logged, never raised."""

    def __init__(self, recorder: PerformanceRecorder | None, job_id: int) -> None:
        self._recorder = recorder
        self._job_id = str(job_id)
        self.source = self._emit_source if recorder is not None else None
        self.source_stage = self._emit_stage if recorder is not None else None

    def _emit_source(self, source_id: uuid.UUID, duration_ms: int, outcome: str) -> None:
        self._span("source", duration_ms, outcome, source_id=str(source_id))

    def _emit_stage(self, source_id: uuid.UUID, stage: str, duration_ms: int, outcome: str) -> None:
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
            self._recorder.span(self._job_id, stage, duration_ms, outcome, source_id=source_id)
        except Exception as exc:  # Telemetry must never affect the edition.
            logger.warning("performance recording failed: %s", type(exc).__name__)
