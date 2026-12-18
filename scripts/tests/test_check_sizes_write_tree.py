"""`--write` dry run on the real tree: no recorded >= 50 row moves, and both name sets pinned.

`scripts/size_pins.py` recomputes both hashes with the same `names_50`/`pin` functions this test
uses, so a train merge re-pins them mechanically after a derived conflict.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import size_pins  # noqa: E402  # pyrefly: ignore[missing-import]

# sha256 of the sorted recorded and written >= 50 names; a split or a new >= 50 file moves these
PINNED_ROWS_50 = "4be3bfc1831f13ba27441f97672652c533109c21b728e52cf4ca4a35ce78fb5d"
#: land_check.py, test_land_check.py; test_view_claims.py; reports_sql/_catalogue.py,
#: reports_sql/windows.py, verify_selection.py, test_visibility_report_windows.py,
#: test_verify_changed_selection.py; pointers.py, reports_sql/selection.py,
#: report_stability_lake.py, test_visibility_report_selection.py; test_blind_inventory.py;
#: test_ci_names_the_size_gate.py; test_curated_walk_templates.py; test_verify_jobs.py;
#: tests_record.py, test_tests_cmd_parallel.py (tests_cmd split to 277); census_classes.py,
#: land_train.py, test_land_train*.py (pass2); worktree_provision.py, test_land_train_tree.py;
#: size_pins.py, test_size_pins.py, test_check_sizes_write_tree.py (land-train-derive-budgets);
#: test_projection_census_consumers.py (worklog-census-decouple-1).
PINNED_WRITTEN_50 = "0a1d3554af65511e24c1d98e091748abfff8ead2ec6de49bfe816e73e8f3dc05"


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
    assert size_pins.pin(size_pins.names_50(recorded)) == PINNED_ROWS_50
    assert size_pins.pin(size_pins.names_50(written)) == PINNED_WRITTEN_50
