"""Truth-join, parametrized-base and file-level gate escape judge witnesses."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from selector_fixture import (  # noqa: E402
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
)

from tools.test_visibility import selector  # noqa: E402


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
    assert judged["truth_joined"] is True and judged["judged"] is False
    assert judged["recall_judgeable"] is False and judged["failures_total"] == 0
    assert judged["truth_runs"] == 1 and judged["universe_size"] == 1
    assert judged["failures"] == 0 and judged["escaped"] == 0
    assert judged["selected_in_run"] == 1 and judged["selected_passed"] == 1
    assert (
        conn.execute(
            "SELECT escaped_nodeids FROM selection_runs WHERE run_id = ?", [run_id]
        ).fetchone()[0]
        is None
    )


def test_compute_escapes_matches_a_selected_parametrized_base_to_its_variants(
    tmp_path: Path,
) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    base_id = "backend/tests/test_composition_pipeline.py::test_walk_fills_sections"
    sel = selector.Selection(
        base=base, head=head, changed_files=["backend/app/composition/walk.py"]
    )
    sel.add(base_id, "import:test")
    run_id = selector.record_selection(conn, sel, "49")
    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "truth-param", later, verdict="red", stage="land-suite")
    _snapshot_at(conn, "truth-param", head)
    variants = [f"{base_id}[case-{i}]" for i in range(3)]
    outcomes = [(variants[0], "failed"), (variants[1], "failed"), (variants[2], "passed")]
    for variant, outcome in outcomes:
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome, signature)"
            " VALUES (?, ?, ?, ?, ?)",
            [
                "truth-param",
                variant,
                "backend/tests/test_composition_pipeline.py",
                outcome,
                None if outcome == "passed" else f"sig-{variant}",
            ],
        )
    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is True and result["escaped"] == 0
    assert result["failures_total"] == 2 and result["failures_in_selected"] == 2
    assert result["selected_in_run"] == 3 and result["selected_passed"] == 1


def test_compute_escapes_scores_a_file_level_gate_selection(tmp_path: Path) -> None:
    conn = _conn()
    conn.execute(
        "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            "gate-sel",
            "pr-1",
            "b" * 40,
            "a" * 40,
            ["backend/tests/test_selected.py"],
            ["imports"],
            ["backend/app/x.py"],
            "verify-changed:selected",
            None,
            None,
            datetime(2026, 1, 1),
        ],
    )
    later = datetime(2026, 1, 2)
    _seed_run(conn, "truth-file", later, verdict="red", stage="land-suite")
    _snapshot_at(conn, "truth-file", "a" * 40)
    conn.execute(
        "INSERT INTO test_results (run_id, nodeid, file, outcome, signature)"
        " VALUES (?, ?, ?, ?, ?)",
        [
            "truth-file",
            "backend/tests/test_selected.py::test_in_file",
            "backend/tests/test_selected.py",
            "failed",
            "sig-selected",
        ],
    )
    conn.execute(
        "INSERT INTO test_results (run_id, nodeid, file, outcome, signature)"
        " VALUES (?, ?, ?, ?, ?)",
        [
            "truth-file",
            "backend/tests/test_blind.py::test_missed",
            "backend/tests/test_blind.py",
            "failed",
            "sig-blind",
        ],
    )
    result = selector.compute_escapes(conn, "gate-sel")
    assert result["policy"] == "file" and result["judged"] is True
    assert result["failures_total"] == 2 and result["failures_in_selected"] == 1
    assert result["escaped"] == 1 and result["escaped_nodeids"] == [
        "backend/tests/test_blind.py::test_missed"
    ]
    assert result["selected_in_run"] == 1 and result["selected_passed"] == 0
