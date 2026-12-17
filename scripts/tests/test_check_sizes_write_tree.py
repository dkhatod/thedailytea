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
PINNED_ROWS_50 = "d480f1ba008f516e5931218fed758694b16701fbdb105d99e1ec7568a13efd54"
#: land_check.py, test_land_check.py; test_view_claims.py; reports_sql/_catalogue.py,
#: reports_sql/windows.py, verify_selection.py, test_visibility_report_windows.py,
#: test_verify_changed_selection.py; pointers.py, reports_sql/selection.py,
#: report_stability_lake.py, test_visibility_report_selection.py; test_blind_inventory.py;
#: test_ci_names_the_size_gate.py; test_curated_walk_templates.py; test_verify_jobs.py;
#: tests_record.py, test_tests_cmd_parallel.py (tests_cmd split to 277); census_classes.py,
#: land_train.py, test_land_train*.py (land-train-pass2); projection_doc.py,
#: projection_quotes.py, rederive_docs.py, test_land_train_derived_docs.py,
#: test_projection_quotes.py, test_rederive_docs.py (land-train-derive-docs);
#: worktree_provision.py, test_land_train_tree.py (land-train-tree-provision); the
#: extraction-probes-1 stack merged onto final5 — fetch/budget.py, story/ingest split,
#: picture_headers, shorts, grab_probe, explain_provenance and its neighbours (pass2).
PINNED_WRITTEN_50 = "8e14b28b6ecbd6aef32b803e327ce20f17e20d9f86572508fbffaadc15aa5405"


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
