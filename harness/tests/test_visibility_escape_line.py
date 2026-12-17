"""The `escapes:` line (`impact_numbers.escape_report` / `escape_line`): its
three states over a synthetic lake fixture.

A recorded selection is **not measured** when there is no truth run at its sha
(no selection rows, or only runs at another sha / on a dirty tree); it is
**judged, 0 not-selected failure pairs** when a truth run at its sha found no
failure outside the selection (the green-landing case the old `scored` counter
printed as NOT REPORTED); and it reports **escaped K of N not-selected failure
pairs** with the excused / pre-existing split and the over-selection fraction
when pairs exist. Split from `test_visibility_impact.py` when that module hit
the 700-line ceiling.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import impact_numbers, selector  # noqa: E402

sys.path.insert(0, str(HERE))

from impact_fixture import (  # noqa: E402
    DEEP_NODEID,
    DEEP_TEST,
    _head,
    _repo,
    _rewrite_c,
    _seed_history,
    insert_result,
    insert_row,
    insert_run,
    seed_conn,
)


def _truth_run(conn: Any, run_id: str, sha: str, at: datetime, *, verdict: str = "green") -> None:
    """A trusted observed run whose clean snapshot names ``sha``."""
    insert_run(
        conn,
        run_id=run_id,
        started_at=at,
        finished_at=at,
        stage="land-suite",
        exit_code=0 if verdict == "green" else 1,
        verdict=verdict,
        passed=0,
        failed=0 if verdict == "green" else 1,
        skipped=0,
        xfail=0,
        host="test-host",
    )
    insert_row(conn, "git_snapshots", run_id=run_id, sha=sha, branch="main", dirty=False)


def _result(
    conn: Any, run_id: str, nodeid: str, file: str, outcome: str, signature: str | None
) -> None:
    insert_result(
        conn,
        run_id=run_id,
        nodeid=nodeid,
        file=file,
        line=1,
        outcome=outcome,
        reason_code=None,
        signature=signature,
        setup_ms=1,
        call_ms=1,
        teardown_ms=1,
        total_ms=3,
        attempt=1,
        skip_reason=None,
    )


def test_escape_line_is_not_measured_without_a_recorded_selection(tmp_path: Path) -> None:
    conn = seed_conn()
    _seed_history(conn)

    report = impact_numbers.escape_report(conn)
    assert report["selections"] == 0 and report["judged"] == 0
    line = impact_numbers.escape_line(report)
    assert line.startswith("escapes: NOT MEASURED (n=0 selections judged)")
    assert "observe affected --record" in line  # the command that would produce it
    assert "0 %" not in line


def test_escape_line_is_not_measured_without_a_truth_run_at_the_selection_sha(
    tmp_path: Path,
) -> None:
    """A recorded selection with only a run at another sha is not judged at all:
    a different-sha run never counts (the old code scored any later run)."""
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    selector.record_selection(conn, sel, "11")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _truth_run(conn, "other-sha", "a" * 40, later)
    _result(
        conn,
        "other-sha",
        "backend/tests/test_typing_faces.py::test_face",
        "backend/tests/test_typing_faces.py",
        "failed",
        "sig-other",
    )

    report = impact_numbers.escape_report(conn)
    assert report["selections"] == 1 and report["judged"] == 0 and report["pairs"] == 0
    line = impact_numbers.escape_line(report)
    assert line.startswith("escapes: NOT MEASURED (n=0 selections judged of 1 recorded)")
    assert "0 %" not in line


def test_escape_line_judges_a_green_truth_run_as_zero_escapes(tmp_path: Path) -> None:
    """The live defect: a recorded selection with a truth run at its sha and no
    not-selected failure printed NOT REPORTED because `scored` counted selections
    with >=1 failure pair. It is judged: 0 not-selected failure pairs, plus
    over-selection (selected tests the run contained and that passed)."""
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    selector.record_selection(conn, sel, "12")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _truth_run(conn, "truth-1", head, later)
    _result(conn, "truth-1", DEEP_NODEID, DEEP_TEST, "passed", None)
    _result(
        conn,
        "truth-1",
        "backend/tests/test_typing_faces.py::test_face",
        "backend/tests/test_typing_faces.py",
        "passed",
        None,
    )

    report = impact_numbers.escape_report(conn)
    assert report["selections"] == 1 and report["judged"] == 1
    assert report["pairs"] == 0 and report["escaped"] == 0
    assert report["selected_in_run"] == 1 and report["selected_passed"] == 1
    line = impact_numbers.escape_line(report)
    assert line.startswith(
        "escapes: judged — 0 not-selected failure pairs · 1 selection(s) judged"
        " · over-selection 1/1"
    )
    assert "NOT MEASURED" not in line


def test_escape_line_reports_a_real_rate_with_its_denominator(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    run_id = selector.record_selection(conn, sel, "9")

    # Base-sha failure: the same nodeid failed on the base tree, so its failure
    # at head is pre-existing, not an escape.
    earlier = datetime(2026, 1, 6)
    _truth_run(conn, "base-1", base, earlier, verdict="red")
    pre = "backend/tests/test_typing_faces.py::test_face_base"
    _result(conn, "base-1", pre, "backend/tests/test_typing_faces.py", "failed", "sig-base")
    # Signature seen before the selection: excused, not an escape.
    seen = "backend/tests/test_api_users.py::test_seen"
    _truth_run(conn, "hist-seen", "b" * 40, earlier, verdict="red")
    _result(conn, "hist-seen", seen, "backend/tests/test_api_users.py", "failed", "sig-seen")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _truth_run(conn, "later-1", head, later, verdict="red")
    escaped = "backend/tests/test_typing_faces.py::test_face"
    _result(conn, "later-1", escaped, "backend/tests/test_typing_faces.py", "failed", "sig-new")
    _result(conn, "later-1", pre, "backend/tests/test_typing_faces.py", "failed", "sig-base-2")
    _result(conn, "later-1", seen, "backend/tests/test_api_users.py", "failed", "sig-seen")
    _result(conn, "later-1", DEEP_NODEID, DEEP_TEST, "failed", "sig-deep")

    report = impact_numbers.escape_report(conn, persist=True)
    assert report["selections"] == 1 and report["judged"] == 1
    assert report["escaped"] == 1 and report["pairs"] == 3  # DEEP_NODEID was selected
    assert report["excused"] == 1 and report["pre_existing"] == 1
    assert report["selected_in_run"] == 1 and report["selected_passed"] == 0
    assert report["rate"] == pytest.approx(1 / 3)
    line = impact_numbers.escape_line(report)
    assert line.startswith(
        "escapes: 1/3 not-selected failure pairs (33.3 %) · excused 1 · pre-existing 1"
        " · 1 selection(s) judged · over-selection 0/1"
    )
    assert conn.execute(
        "SELECT escaped_nodeids FROM selection_runs WHERE run_id = ?", [run_id]
    ).fetchone()[0] == [escaped]


def test_escape_report_is_read_only_safe(tmp_path: Path) -> None:
    """`observe affected` opens the lake read-only; scoring must not write."""
    root, base = _repo(tmp_path)
    conn = seed_conn()
    _seed_history(conn)
    head = _head(root, _rewrite_c)
    sel = selector.select_tests(conn, base, head_sha=head, root=root)
    selector.record_selection(conn, sel, "10")

    report = impact_numbers.escape_report(conn, persist=False)
    assert report["selections"] == 1 and report["judged"] == 0
    assert (
        conn.execute("SELECT escaped_nodeids FROM selection_runs WHERE pr = '10'").fetchone()[0]
        is None
    )
