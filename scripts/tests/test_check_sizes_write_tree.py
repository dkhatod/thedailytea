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
PINNED_ROWS_50 = "31595f8dcaa386ceb17b4aee53908a96b13056c94c28db5cc3ac6d2e6f51dd7a"
#: this branch adds land_check.py, test_land_check.py; land/final5 adds test_view_claims.py;
#: test-window-receipts adds reports_sql/_catalogue.py, reports_sql/windows.py, verify_selection.py,
#: test_visibility_report_windows.py, test_verify_changed_selection.py; selection-cost-pass2 adds
#: pointers.py, reports_sql/selection.py, report_stability_lake.py,
#: test_visibility_report_selection.py; blind-selection-edges-pass2 adds test_blind_inventory.py;
#: ci-calls-floor-pass2 adds test_ci_names_the_size_gate.py; curated-prune-templates adds
#: test_curated_walk_templates.py; ci-green-workflow adds test_verify_jobs.py.
PINNED_WRITTEN_50 = "56908b70c16f478426e4d8f35e7007241c55fb789cefa32b0e327c8ea6e9ac57"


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
