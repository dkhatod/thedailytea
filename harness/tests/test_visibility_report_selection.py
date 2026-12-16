"""Selection-cost report: what a verify-changed selection cost in its own run.

One ``selection_runs`` row joined to its run's ``test_results`` on ``run_id`` and ``file``:
selected files, timed tests, results count, selected ms, the run's suite ms, share of the run and
the worst 3 files by ms. A receipt-only run has no per-test rows and must not be counted; an empty
lake renders the report's absence note and ``--strict`` exits 2 per the report contract.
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


def _row(md: str, run_id: str) -> list[str]:
    lines = [ln for ln in md.splitlines() if ln.startswith(f"| {run_id} |")]
    assert len(lines) == 1, f"expected one row for {run_id}, got {lines}"
    return _cells(lines[0])


def _seed_selection_lake(conn: Any) -> None:
    """One test-bearing run plus one verify-changed selection over four of its six files."""
    insert_run(
        conn,
        run_id="r1",
        started_at="2026-02-01T09:00:00",
        finished_at="2026-02-01T09:01:00",
        stage="verify",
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
    row = _row(md, "r1")
    header = _cells(next(ln for ln in md.splitlines() if ln.startswith("| run_id |")))
    got = dict(zip(header, row, strict=True))
    assert got["mode"] == "verify-changed:selected"
    assert got["selected_files"] == "4"
    assert got["selected_tests"] == "5"  # timed selected tests; the skipped one has no timing
    assert got["results"] == "6"  # matched results, including the untimed skipped one
    assert got["selected_ms"] == "191"  # 100 + 50 + 30 + 10 + 1
    assert got["suite_ms"] == "691"  # selected 191 + unselected 500
    assert got["share_pct"] == "27.6"
    # worst 3 only: the 1 ms file is named in selected_files, not in the top three
    assert got["worst3"] == ("test_a.py 150ms, test_b.py 30ms, test_d.py 10ms")


def test_receipt_only_selection_is_not_counted() -> None:
    """A selection row on a receipt run (no test_results) is excluded, not a zero cost."""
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
        insert_row(
            conn,
            "selection_runs",
            run_id="receipt-abc",
            pr="local",
            base_sha="a" * 40,
            head_sha="b" * 40,
            selected_nodeids=["test_a.py"],
            reasons=["new-test:test_a.py"],
            changed_files=["app/x.py"],
            mode="verify-changed:selected",
            escaped_nodeids=None,
            escaped_signatures=None,
            created_at="2026-02-01T09:02:05",
        )
        md = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    assert "receipt-abc" not in md
    assert "| r1 |" in md

    # A lake whose only selection row is receipt-only renders the absence note, not a zero.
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
        empty = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in empty
    assert reports.EMPTY_NOTES[REPORT] in empty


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
