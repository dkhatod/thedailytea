"""The closed vocabulary of job-span stages the recorder accepts.

Split out of `telemetry.py` so the allow-list (and the compose families it shares with the
composer) has its own small owner: `span()` refuses any stage name outside this set, which
is the cardinality and privacy contract — fixed names only, never a desk, candidate or
content string. The compose family names live once in `app.compose_families`.
"""

from __future__ import annotations

from app.compose_families import FAMILIES

#: Per-source stages: `source_id` is required on these and refused on every other stage.
SOURCE_STAGES = frozenset({"source", "fetch", "store"})

#: Job pipeline stages recorded by the worker.
JOB_STAGES = frozenset({"refresh", "pictures", "compose", "persist", "job"})

#: The eight compose families (one aggregated row per family per compose job).
COMPOSE_STAGES = frozenset(FAMILIES)

#: Everything `PerformanceRecorder.span` accepts.
ALLOWED_STAGES = JOB_STAGES | SOURCE_STAGES | COMPOSE_STAGES
