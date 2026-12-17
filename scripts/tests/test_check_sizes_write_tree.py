"""`--write` dry run on the real tree: no recorded >= 50 row moves, and both name sets pinned."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]

# sha256 of the sorted recorded and written >= 50 names; a split or a new >= 50 file moves these
PINNED_ROWS_50 = "6f6af39753d09bab8f8015ebbe9bbf5ca20779f0e1be565bbe45b5d4547fbe17"
#: this branch adds scripts/land_check.py and scripts/tests/test_land_check.py to that set;
#: land/final5 adds scripts/tests/test_view_claims.py; test-window-receipts adds
#: reports_sql/_catalogue.py, reports_sql/windows.py, verify_selection.py,
#: test_visibility_report_windows.py and test_verify_changed_selection.py;
#: selection-cost-pass2 adds pointers.py, reports_sql/selection.py,
#: report_stability_lake.py and test_visibility_report_selection.py; verify-changed-parallel adds
#: scripts/tests_record.py and scripts/tests/test_tests_cmd_parallel.py (tests_cmd split to 277).
PINNED_WRITTEN_50 = "f33c1064c22ad0366ac61d3bd6a5e722ce8357520feb08328c624bbbc4f56f80"


def test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scratch only: the recorded delta is empty and both >= 50 name sets are pinned."""
    real = SCRIPTS / "size_budgets.json"
    recorded = json.loads(real.read_text())
    scratch = tmp_path / "size_budgets.json"
    scratch.write_text(real.read_text(), encoding="utf-8")
    monkeypatch.setattr(check_sizes, "BUDGETS", scratch)

    assert check_sizes.main(["--write"]) == 0
    written = json.loads(scratch.read_text())
    small = check_sizes.SMALL_FILE_LINES
    changed = {
        r: (o, written.get(r)) for r, o in recorded.items() if o >= small and written.get(r) != o
    }
    assert changed == {}  # no recorded >= 50 row raised, dropped, or lowered
    names = sorted(r for r, n in recorded.items() if n >= small)
    assert hashlib.sha256("\n".join(names).encode()).hexdigest() == PINNED_ROWS_50
    names = sorted(r for r, n in written.items() if n >= small)
    assert hashlib.sha256("\n".join(names).encode()).hexdigest() == PINNED_WRITTEN_50
