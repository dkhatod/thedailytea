"""Worker-side telemetry adapters: bound callbacks that never affect a job.

One `JobTelemetry` binds a recorder to a job id. Its methods are the callbacks the
compose path passes to `ComposeService`: the job's own stage spans and the eight
compose family rows (`stages`). The per-source `on_source`/`on_stage` callbacks live
in `app.worker_source_telemetry`; with no recorder every method is a no-op, so a
caller never branches on whether telemetry is on.
"""

from __future__ import annotations

import time
from collections.abc import Mapping

from app.worker_source_telemetry import SourceSpans


class JobTelemetry(SourceSpans):
    """Best-effort spans for one job; errors are logged, never raised."""

    def stage(self, name: str, since: float, outcome: str) -> None:
        self._span(name, round((time.monotonic() - since) * 1000), outcome)

    def stages(self, mapping: Mapping[str, int], outcome: str) -> None:
        """One row per compose family for this job, from its aggregated milliseconds."""
        for name, ms in sorted(mapping.items()):
            self._span(name, ms, outcome)
