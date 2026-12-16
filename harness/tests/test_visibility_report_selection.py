"""Selection-cost report: what a verify-changed selection cost in its test-bearing run.

One ``selection_runs`` row joined to the run's ``test_results`` on ``run_id`` and the selected
file (nodeid-shaped or ``./``-prefixed entries normalised): selected files, timed tests, results
count, selected ms, the run's suite ms, share of the run, the worst 3 files and the ``pr`` key.
A row whose run is a receipt (no per-test rows, by contract) or a ``sel-…`` selection id is shown
as *not measured*, never dropped and never a zero; shadow-selector rows are not this report. An
empty lake renders the report's absence note and ``--strict`` exits 2 per the report contract.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import reports  # noqa: E402

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_result = _seedutil.insert_result
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

REPORT = "selection-cost"


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _table(md: str) -> list[dict[str, str]]:
    header = _cells(next(ln for ln in md.splitlines() if ln.startswith("| run_id |")))
    return [
        dict(zip(header, _cells(ln), strict=True))
        for ln in md.splitlines()
        if ln.startswith("| ") and not ln.startswith(("| run_id", "| ---"))
    ]


def _row(md: str, run_id: str, pr: str = "local") -> dict[str, str]:
    matches = [row for row in _table(md) if row["run_id"] == run_id and row["pr"] == pr]
    assert len(matches) == 1, f"expected one row for {run_id}/{pr}, got {matches}\n{md}"
    return matches[0]


def _seed_selection_lake(conn: Any) -> None:
    """One verify-changed test-bearing run plus a selection over four of its five files."""
    insert_run(
        conn,
        run_id="r1",
        started_at="2026-02-01T09:00:00",
        finished_at="2026-02-01T09:01:00",
        stage="verify-changed",
        exit_code=0,
        verdict="trustworthy",
    )
    results = (
        ("test_a.py::test_one", "test_a.py", "passed", 100.0),
        ("test_a.py::test_two", "test_a.py", "passed", 50.0),
        ("test_b.py::test_one", "test_b.py", "passed", 30.0),
        ("test_d.py::test_one", "test_d.py", "passed", 10.0),
        ("test_d.py::test_skip", "test_d.py", "skipped", None),
        ("test_e.py::test_one", "test_e.py", "passed", 1.0),
        ("test_c.py::test_not_selected", "test_c.py", "passed", 500.0),
    )
    for nodeid, file, outcome, total_ms in results:
        insert_result(
            conn,
            run_id="r1",
            nodeid=nodeid,
            file=file,
            line=1,
            outcome=outcome,
            total_ms=total_ms,
            attempt=1,
        )
    insert_row(
        conn,
        "selection_runs",
        run_id="r1",
        pr="local",
        base_sha="a" * 40,
        head_sha="b" * 40,
        selected_nodeids=["test_a.py", "test_b.py", "test_d.py", "test_e.py"],
        reasons=[
            "new-test:test_a.py",
            "new-test:test_b.py",
            "new-test:test_d.py",
            "new-test:test_e.py",
        ],
        changed_files=["app/x.py"],
        mode="verify-changed:selected",
        escaped_nodeids=None,
        escaped_signatures=None,
        created_at="2026-02-01T09:01:05",
    )


def test_selection_cost_report_is_registered() -> None:
    """Red first: the report name exists in the registry and the catalogue."""
    assert REPORT in reports.REPORTS
    assert REPORT in reports.list_reports()
    assert REPORT in reports.EMPTY_NOTES


def test_selection_cost_join_reports_selected_files_and_cost() -> None:
    conn = seed_conn()
    try:
        _seed_selection_lake(conn)
        md = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" not in md
    got = _row(md, "r1")
    assert got["pr"] == "local"
    assert got["mode"] == "verify-changed:selected"
    assert got["selected_files"] == "4"
    assert got["selected_tests"] == "5"  # timed selected tests; the skipped one has no timing
    assert got["results"] == "6"  # matched results, including the untimed skipped one
    assert got["selected_ms"] == "191"  # 100 + 50 + 30 + 10 + 1
    assert got["suite_ms"] == "691"  # selected 191 + unselected 500
    assert got["share_pct"] == "27.6"
    # worst 3 only: the 1 ms file is named in selected_files, not in the top three
    assert got["worst3"] == "test_a.py 150ms, test_b.py 30ms, test_d.py 10ms"
    assert got["status"] == "measured"


def test_receipt_or_selection_id_rows_are_shown_not_measured() -> None:
    """A receipt carries no test_results; a sel-… id is not a run. Both read not measured."""
    conn = seed_conn()
    try:
        _seed_selection_lake(conn)
        insert_run(
            conn,
            run_id="receipt-abc",
            started_at="2026-02-01T09:02:00",
            finished_at="2026-02-01T09:02:10",
            stage="receipt",
            exit_code=0,
            verdict="receipt",
        )
        for run_id, created in (
            ("receipt-abc", "2026-02-01T09:02:05"),
            ("sel-20260201T090300-deadbeef", "2026-02-01T09:03:00"),
        ):
            insert_row(
                conn,
                "selection_runs",
                run_id=run_id,
                pr="local",
                base_sha="a" * 40,
                head_sha="b" * 40,
                selected_nodeids=["test_a.py"],
                reasons=["new-test:test_a.py"],
                changed_files=["app/x.py"],
                mode="verify-changed:selected",
                escaped_nodeids=None,
                escaped_signatures=None,
                created_at=created,
            )
        md = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    receipt = _row(md, "receipt-abc")
    assert receipt["status"] == "not measured"
    assert receipt["selected_files"] == "1"
    assert receipt["selected_tests"] == "" and receipt["selected_ms"] == ""
    assert receipt["suite_ms"] == "" and receipt["share_pct"] == ""
    sel = _row(md, "sel-20260201T090300-deadbeef")
    assert sel["status"] == "not measured"
    assert "| r1 |" in md

    # A lake whose only selection row has no test-bearing run renders that row, never "0 rows".
    conn = seed_conn()
    try:
        insert_run(conn, run_id="receipt-only", stage="receipt", verdict="receipt")
        insert_row(
            conn,
            "selection_runs",
            run_id="receipt-only",
            pr="local",
            selected_nodeids=["test_a.py"],
            mode="verify-changed:selected",
            created_at="2026-02-01T09:02:05",
        )
        only = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" not in only
    assert _row(only, "receipt-only")["status"] == "not measured"


def test_pr_is_a_column_and_nodeid_and_dot_slash_entries_are_normalised() -> None:
    """The PK is (run_id, pr); a second pr on the same run is distinguishable and joins files."""
    conn = seed_conn()
    try:
        _seed_selection_lake(conn)
        insert_row(
            conn,
            "selection_runs",
            run_id="r1",
            pr="42",
            base_sha="a" * 40,
            head_sha="b" * 40,
            selected_nodeids=["./test_a.py", "test_b.py::test_one"],
            reasons=["new-test:test_a.py", "new-test:test_b.py"],
            changed_files=["app/x.py"],
            mode="verify-changed:selected",
            escaped_nodeids=None,
            escaped_signatures=None,
            created_at="2026-02-01T09:01:06",
        )
        md = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    local = _row(md, "r1", "local")
    other = _row(md, "r1", "42")
    assert local["selected_files"] == "4" and other["selected_files"] == "2"
    assert other["selected_tests"] == "3"  # test_a.py (2) + test_b.py (1)
    assert other["results"] == "3"
    assert other["selected_ms"] == "180"
    assert other["share_pct"] == "26"
    assert other["worst3"] == "test_a.py 150ms, test_b.py 30ms"


def test_shadow_selector_rows_are_not_selection_cost_rows() -> None:
    """`coverage`/`fallback`/`all` rows carry nodeids and a sel-… id: not this report."""
    conn = seed_conn()
    try:
        _seed_selection_lake(conn)
        insert_row(
            conn,
            "selection_runs",
            run_id="sel-shadow",
            pr="7",
            selected_nodeids=["test_a.py::test_one"],
            reasons=["imports"],
            mode="coverage",
            created_at="2026-02-01T09:05:00",
        )
        md = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    assert "sel-shadow" not in md
    assert [row["run_id"] for row in _table(md)] == ["r1"]


def test_empty_lake_renders_the_note_and_strict_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tdt_test_visibility import cli
    from tdt_test_visibility.lake import connect

    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    connect().close()  # an empty lake file: measured, and found empty
    rc = cli.main(["report", REPORT, "--strict"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "0 rows matched" in captured.out
    assert reports.EMPTY_NOTES[REPORT] in captured.out
    assert "nothing measured" in captured.err
    assert "rows=0" in captured.err

    # Non-strict stays a reading, not a gate.
    rc_plain = cli.main(["report", REPORT])
    captured = capsys.readouterr()
    assert rc_plain == 0
    assert reports.EMPTY_NOTES[REPORT] in captured.out
