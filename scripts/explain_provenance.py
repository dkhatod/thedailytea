"""The provenance table's public door: `Provenance` and every `make` target's three facts.

The rows are data and live in `explain_provenance_rows.py`; they moved there when the 700-line
ceiling met the union of the `land-train` and `grab-probe` rows. The perf/eval rows live in
`explain_provenance_perf.py` so that module keeps its recorded budget. This module re-exports
both names, so a caller that imported `explain_provenance.Provenance` or `.PROVENANCE` is
unchanged.
"""

from __future__ import annotations

from explain_provenance_perf import PERF_ROWS  # pyrefly: ignore[missing-import]
from explain_provenance_rows import PROVENANCE as _ROWS  # pyrefly: ignore[missing-import]
from explain_provenance_rows import Provenance  # pyrefly: ignore[missing-import]

LANE_FINISH = Provenance(
    "lane-finish",
    "none",
    0,
    "manual",
    declared="a lane runs it at its final tracked tip and reads its receipt; "
    "harness/devx/lane_finish.py is the gate itself and no other code consumes the "
    "printed receipt, so manual with 0 readers is the honest row",
)
PREPUSH = Provenance(
    "prepush",
    "none",
    1,
    "manual",
    declared="a lane runs it before pushing and reads its one-line-per-stage verdict; it "
    "composes land-check plus the local diff/docs checks and is never a CI invoker",
)
COMPOSE_EXT = Provenance(
    "compose-ext",
    "none",
    1,
    "gate:selftest",
    declared="harness/selftest.toml's [[instrument]] row runs `make compose-ext` and grades "
    "a clean check (valid) and an unknown pack refusal (invalid), so `make selftest` is the "
    "invoker and a reader; the pack authoring preview is its own answer",
)
EXT = Provenance(
    "ext",
    "the scaffolded plugin folder (`ext new`)",
    1,
    "gate:selftest",
    declared="read by `harness/selftest.toml`'s `[[instrument]]` row: `make selftest` runs "
    "`make ext` to check the shared example and refuse a missing folder; `new` writes the "
    "plugin folder it creates and `list` prints the catalogue, while the instrument grading is "
    "the code reader this tree counts",
)
PROVENANCE: tuple[Provenance, ...] = (*_ROWS, *PERF_ROWS, LANE_FINISH, PREPUSH, COMPOSE_EXT, EXT)

__all__ = ["PROVENANCE", "Provenance"]
