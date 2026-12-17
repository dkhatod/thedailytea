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
PINNED_ROWS_50 = "e8c03ba3d98bb065b6742636e27b6762cc055070aba47bc8d2f67fc8798b66cf"
#: land_check.py, test_land_check.py; test_view_claims.py; reports_sql/_catalogue.py,
#: reports_sql/windows.py, verify_selection.py, test_visibility_report_windows.py,
#: test_verify_changed_selection.py; pointers.py, reports_sql/selection.py,
#: report_stability_lake.py, test_visibility_report_selection.py; test_blind_inventory.py;
#: test_ci_names_the_size_gate.py; test_curated_walk_templates.py; test_verify_jobs.py;
#: tests_record.py, test_tests_cmd_parallel.py (tests_cmd split to 277); census_classes.py,
#: land_train.py, test_land_train*.py (land-train-pass2); projection_doc.py,
#: projection_quotes.py, rederive_docs.py, test_land_train_derived_docs.py,
#: test_projection_quotes.py, test_rederive_docs.py (land-train-derive-docs);
#: explain_provenance_rows.py, census_classes_different.py, test_refresh_defer_db.py,
#: test_telemetry_source.py (refresh-decisions-1-pass2).
PINNED_WRITTEN_50 = "9a806fadba6e82ecb44a4f4921bbf62972be3014efcab0c76ce0bdd8f956783a"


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
