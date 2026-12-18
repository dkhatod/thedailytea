"""The perf and probe rows of the provenance table, split from `explain_provenance_rows.py`.

That module sits at its recorded budget (683 lines); the three rows the eval/perf stack adds
live here and the public door merges them into one `PROVENANCE` tuple. Data only; the
`Provenance` class and its convention have one owner in `explain_provenance_rows.py`.
"""

from __future__ import annotations

from explain_provenance_rows import Provenance  # pyrefly: ignore[missing-import]

PERF_ROWS: tuple[Provenance, ...] = (
    Provenance("check-perf", "none", 1, "gate:verify-static"),
    Provenance("bench", "harness/perf/bench.json", 0, "manual"),  # [[registered]], no code reader
    Provenance("eval", "harness/perf/eval.json", 1, "manual"),  # read by check_perf.py
)
