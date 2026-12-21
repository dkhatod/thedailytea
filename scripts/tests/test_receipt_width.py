"""The two fields that price a run's real width, and why they are not in `test_memguard.py`.

`workers` and `children_peak` are the pair LAW-QUEUE 60 needed and the row could not carry: `njobs`
alone cannot distinguish a run whose argv the guard clamped (`workers 18`, `njobs 2`) from a run
whose *child* was clamped at the source by the capacity profile (`workers 18`, `children_peak 2`).

They live here rather than in `scripts/tests/test_memguard.py` because that file is at its size
budget (177 lines, exactly): the split is a file doing one job instead of a ceiling being raised,
and the assertion below is still about the row `memguard.sh` writes, run through the real guard.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

#: The sibling that owns "spawn `scripts/memguard.sh` and read the row it wrote". Imported rather
#: than re-implemented: two copies of how the guard is started is two answers to what a receipt is.
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from test_memguard import run  # noqa: E402  # pyrefly: ignore[missing-import]


def test_the_row_prices_the_fleets_real_width_not_only_its_argv(tmp_path: Path) -> None:
    """`workers` is what the lane asked for and `children_peak` is what it really held.

    `njobs` alone could not distinguish the two failures LAW-QUEUE 60 is about: a run whose argv was
    clamped by the guard (`workers 18`, `njobs 2`) and a run whose *child* was clamped at the source
    by the profile (`workers 18`, `children_peak 2`). A receipt that priced neither would let the
    capacity table recommend a rung from a width nobody ever measured.
    """
    receipt = tmp_path / "receipt.txt"
    rows = tmp_path / "runs" / "receipts.jsonl"
    # A not-a-pytest command: `workers` must be null (no width was asked) while `children_peak` is
    # still a measured number -- the census runs for every guarded child, not only for suites.
    rc, written = run(["512", "30", "sh", "-c", "sleep 0.3"], receipt, rows=rows)
    assert rc == 0, written
    row = json.loads(rows.read_text().splitlines()[-1])
    assert "workers" in row, row
    assert row["workers"] is None, row
    assert isinstance(row["children_peak"], int), row
    assert row["children_peak"] >= 0, row
