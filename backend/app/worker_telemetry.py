"""Worker-side telemetry adapters: bound callbacks that never affect a job.

One `JobTelemetry` binds a recorder to a job id. Its methods are the callbacks the
compose path passes to `ComposeService`: the job's own stage spans and the eight
compose family rows (`stages`). `sink` is the `on_stage` callback the composer reports
into — `None` with no recorder bound, so a compose without listeners pays no stage
clock read and accumulates nothing. The per-source `on_source`/`on_stage` callbacks
live in `app.worker_source_telemetry`; with no recorder every method is a no-op, so a
caller never branches on whether telemetry is on.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import TYPE_CHECKING

from app.worker_source_telemetry import SourceSpans

if TYPE_CHECKING:
    from app.compose_families import OnStage
    from app.telemetry import PerformanceRecorder


class JobTelemetry(SourceSpans):
    """Best-effort spans for one job; errors are logged, never raised."""

    def __init__(self, recorder: PerformanceRecorder | None, job_id: int) -> None:
        super().__init__(recorder, job_id)
        self._ms: dict[str, int] = {}

    def stage(self, name: str, since: float, outcome: str) -> None:
        self._span(name, round((time.monotonic() - since) * 1000), outcome)

    @property
    def sink(self) -> OnStage | None:
        """The composer's `on_stage` callback, or None when no recorder is bound."""
        return self.collect if self._recorder is not None else None

    def collect(self, name: str, ms: int) -> None:
        """Sum one family's milliseconds across this job's compose calls."""
        self._ms[name] = self._ms.get(name, 0) + ms

    def stages(self, mapping: Mapping[str, int], outcome: str) -> None:
        """One row per compose family for this job, from its aggregated milliseconds."""
        for name, ms in sorted(mapping.items()):
            self._span(name, ms, outcome)

    def totals(self, outcome: str) -> None:
        """Report this job's accumulated compose families, one row each."""
        self.stages(self._ms, outcome)
