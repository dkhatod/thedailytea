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

WHERE = Provenance(
    "where",
    "none",
    1,
    "gate:selftest",
    declared="harness/selftest.toml runs make where for its text and for the empty-REL "
    "refusal; selftest reads the map record scripts/context_map.py returns",
)
PROVENANCE: tuple[Provenance, ...] = (*_ROWS, *PERF_ROWS, WHERE)

__all__ = ["PROVENANCE", "Provenance"]
