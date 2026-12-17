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
PINNED_ROWS_50 = "216e38f7c42e71fdc4edff175dfd5f18f57010be57925b939d50ee9bb620db77"
#: this branch adds scripts/land_check.py and scripts/tests/test_land_check.py to that set;
#: land/final5 adds scripts/tests/test_view_claims.py; test-window-receipts adds
#: reports_sql/_catalogue.py, reports_sql/windows.py, verify_selection.py,
#: test_visibility_report_windows.py and test_verify_changed_selection.py;
#: selection-cost-pass2 adds pointers.py, reports_sql/selection.py,
#: report_stability_lake.py and test_visibility_report_selection.py; blind-selection-edges-pass2
#: adds scripts/tests/test_blind_inventory.py; lane/ci-calls-floor-pass2 adds
#: scripts/tests/test_ci_names_the_size_gate.py past 50 lines (no recorded budget) and
#: splits scripts/explain_shape_steps.py 79 -> 74; lane/escape-line-semantics adds
#: escape_scoring.py and splits selector/escape tests into their own modules;
#: lane/escape-at-landing adds scripts/escape_rate.py, scripts/tests/test_escape_rate.py,
#: scripts/parameter_inputs_escape_rate.py and evidence/projection/census_tables.py, and
#: re-records evidence/projection/census.py 929 -> 645 after that split.
PINNED_WRITTEN_50 = "ab4794a6504f5b07374181097a8910173f74d042d9b1079402b4a2bedda26883"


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
