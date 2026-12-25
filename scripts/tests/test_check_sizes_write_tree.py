"""`--write` dry run on the real tree: no recorded >= 50 row moves, and all pins match.

`scripts/size_pins.py` recomputes the three hashes with the same functions this test uses, so a
train merge re-pins them mechanically after a derived conflict.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import size_pins  # noqa: E402  # pyrefly: ignore[missing-import]

# sha256 of the sorted recorded and written >= 50 names; a split or a new >= 50 file moves these
PINNED_ROWS_50 = "360c5bca4d30c306cb7b9029903230ea198abb84cc900b1e67303d7f6ce45a35"
PINNED_BUDGETS = "4da426eac14f457bbcec247f7ff9bb64b50f41e54f8bd19fc05eaca1f33921d0"
#: land_check.py, test_land_check.py; test_view_claims.py; reports_sql/_catalogue.py,
#: reports_sql/windows.py, verify_selection.py, test_visibility_report_windows.py,
#: test_verify_changed_selection.py; pointers.py, reports_sql/selection.py,
#: report_stability_lake.py, test_visibility_report_selection.py; test_blind_inventory.py;
#: test_ci_names_the_size_gate.py; test_curated_walk_templates.py; test_verify_jobs.py;
#: tests_record.py, test_tests_cmd_parallel.py (tests_cmd split to 277); census_classes.py,
#: land_train.py, test_land_train*.py (pass2); worktree_provision.py, test_land_train_tree.py;
#: size_pins.py, test_size_pins.py, test_check_sizes_write_tree.py (land-train-derive-budgets).
PINNED_WRITTEN_50 = "360c5bca4d30c306cb7b9029903230ea198abb84cc900b1e67303d7f6ce45a35"


def test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scratch only: the recorded delta is empty and both >= 50 name sets are pinned."""
    if os.environ.get("DERIVED_GATE_MODE") == "source":
        return
    real = SCRIPTS / "size_budgets.json"
    recorded = json.loads(real.read_text())
    scratch = tmp_path / "size_budgets.json"
    scratch.write_text(real.read_text(), encoding="utf-8")
    real_reasons = SCRIPTS / "size_debt_reasons.json"
    (tmp_path / "size_debt_reasons.json").write_text(real_reasons.read_text(), encoding="utf-8")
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
    assert size_pins.table_pin(recorded) == PINNED_BUDGETS
