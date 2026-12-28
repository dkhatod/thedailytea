"""Selector escape scoring (`selector.compute_escapes`): the truth-run join, the
excused / pre-existing exclusions, and the over-selection counts.

The falsifier's must-not-find side lives here, one test per rule: a selected
test that ran lands in `selected_in_run` (and passed ones in `selected_passed`);
a repeat signature moves to `excused`; a base-sha failure to `pre_existing` at a
clean `base_sha != head_sha`; a run at another sha (or on a dirty tree) never counts.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from selector_fixture import (  # noqa: E402
    API,
    PLUG,
    WALK,
    _conn,
    _head,
    _repo,
    _rewrite_lines,
    _seed_lake,
    _seed_result,
    _seed_run,
    _select,
    _snapshot_at,
    insert_run,
)

from tools.test_visibility import selector  # noqa: E402


def test_record_and_compute_escapes(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "42")

    row = conn.execute(
        "SELECT pr, mode, selected_nodeids, reasons, changed_files"
        " FROM selection_runs WHERE run_id = ?",
        [run_id],
    ).fetchone()
    assert row[0] == "42" and row[1] == "coverage"
    assert row[2] == sel.nodeids()
    assert len(row[3]) == len(row[2])  # reasons align with selected_nodeids
    assert "backend/app/composition/walk.py" in row[4]

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "later-1", later, verdict="red", stage="land-suite")
    _snapshot_at(conn, "later-1", head)
    _seed_result(conn, "later-1", PLUG, "failed", "sigP1")  # flaky + seen -> excused
    _seed_result(conn, "later-1", API, "failed", "sigNEW")  # new sig -> escape
    _seed_result(conn, "later-1", WALK, "failed", "sigZ")  # selected -> not escape

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is True
    assert result["escaped_nodeids"] == [API]
    assert result["escaped_signatures"] == ["sigNEW"]
    assert result["escaped"] == 1 and result["excused"] == 1
    assert result["failures"] == 2  # not-selected failure pairs considered
    assert result["rate"] == 0.5
    # Over-selection: only WALK of the selected nodeids was in the truth run, and
    # it failed -- so one selected test ran and none passed.
    assert result["selected_in_run"] == 1 and result["selected_passed"] == 0
    persisted = conn.execute(
        "SELECT escaped_nodeids, escaped_signatures FROM selection_runs WHERE run_id = ?",
        [run_id],
    ).fetchone()
    assert persisted == ([API], ["sigNEW"])


def test_compute_escapes_unknown_run_raises(tmp_path: Path) -> None:
    conn = _conn()
    with pytest.raises(ValueError, match="unknown selection run"):
        selector.compute_escapes(conn, "sel-missing")


def test_compute_escapes_counts_only_a_clean_run_at_the_selection_sha(tmp_path: Path) -> None:
    """A run at another sha, or a dirty tree, is not a truth run: it never counts,
    and an unjudged selection stays unscored (NULL), not zero escapes."""
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "43")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "other-sha", later, verdict="red", stage="land-suite")
    _snapshot_at(conn, "other-sha", "f" * 40)
    _seed_result(conn, "other-sha", API, "failed", "sigNEW")
    _seed_run(conn, "dirty-tree", later, verdict="red", stage="land-suite")
    _snapshot_at(conn, "dirty-tree", head, dirty=True)
    _seed_result(conn, "dirty-tree", API, "failed", "sigNEW")

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is False and result["base_excusal"] == "unknown_no_base_run"
    assert result["failures"] == 0 and result["escaped"] == 0 and result["selected"] > 0
    assert result["escaped_nodeids"] == []
    persisted = conn.execute(
        "SELECT escaped_nodeids FROM selection_runs WHERE run_id = ?", [run_id]
    ).fetchone()[0]
    assert persisted is None


def test_compute_escapes_a_repeat_signature_moves_to_excused(tmp_path: Path) -> None:
    """A failure whose signature was seen before the selection is excused, not escaped."""
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "44")

    truth = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "truth-1", truth, verdict="red", stage="land-suite")
    _snapshot_at(conn, "truth-1", head)
    _seed_result(conn, "truth-1", API, "failed", "sigA")  # sigA seen twice in history
    _seed_result(conn, "truth-1", WALK, "passed")

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is True
    assert result["failures"] == 1  # the not-selected pair stays in the denominator
    assert result["excused"] == 1 and result["escaped"] == 0
    assert result["escaped_nodeids"] == []
    assert result["selected_in_run"] == 1 and result["selected_passed"] == 1


def test_compute_escapes_a_base_sha_failure_is_pre_existing(tmp_path: Path) -> None:
    """A not-selected test already failing at the selection's base_sha is
    pre-existing, not an escape; the denominator still carries the pair."""
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "45")

    earlier = datetime(2026, 6, 1)
    insert_run(
        conn,
        run_id="base-1",
        started_at=earlier,
        finished_at=earlier,
        stage="verify",
        exit_code=1,
        verdict="red",
        passed=0,
        failed=1,
        skipped=0,
        xfail=0,
        host="test-host",
    )
    _snapshot_at(conn, "base-1", base)
    _seed_result(conn, "base-1", API, "failed", "sigBASE")
    truth = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "truth-1", truth, verdict="red", stage="land-suite")
    _snapshot_at(conn, "truth-1", head)
    _seed_result(conn, "truth-1", API, "failed", "sigNEW")

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is True and result["base_excusal"] == "applied"
    assert result["failures"] == 1 and result["pre_existing"] == 1 and result["base_sha"] == base
    assert result["escaped"] == 0 and result["excused"] == 0


def test_compute_escapes_requires_a_full_land_suite_truth_run(tmp_path: Path) -> None:
    """A clean observed run at the selection's sha is only a truth run when it is the landing's
    full `stage='land-suite'` run: a partial stage at the same sha (e.g. `ci-backend-fast`) never
    judged a selection, or tests it never executed would read as 'no escapes'."""
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "46")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "partial-1", later, verdict="red", stage="verify")
    _snapshot_at(conn, "partial-1", head)
    _seed_result(conn, "partial-1", WALK, "passed")

    partial = selector.compute_escapes(conn, run_id)
    assert partial["judged"] is False
    assert partial["truth_runs"] == 0
    assert (
        conn.execute(
            "SELECT escaped_nodeids FROM selection_runs WHERE run_id = ?", [run_id]
        ).fetchone()[0]
        is None
    )

    _seed_run(conn, "landing-1", later, verdict="green", stage="land-suite")
    _snapshot_at(conn, "landing-1", head)
    _seed_result(conn, "landing-1", WALK, "passed")

    judged = selector.compute_escapes(conn, run_id)
    assert judged["judged"] is True
    assert judged["truth_runs"] == 1
    assert judged["failures"] == 0 and judged["escaped"] == 0
    assert judged["selected_in_run"] == 1 and judged["selected_passed"] == 1
