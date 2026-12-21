"""Skip census groups by the scrubbed skip_reason text when present, else reason_code."""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, reports  # noqa: E402

KNOWN_XFAIL = "known flake in parser"


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def test_skip_census_groups_by_skip_reason_with_reason_code_fallback() -> None:
    conn = duckdb.connect(":memory:")
    try:
        lake.ensure_schema(conn)
        conn.execute(
            "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code, verdict,"
            " passed, failed, skipped, xfail, host) VALUES ('r1',"
            " TIMESTAMP '2026-01-01 09:00:00', TIMESTAMP '2026-01-01 09:05:00', 'suite',"
            " 0, 'green', 1, 0, 5, 2, 'mac')"
        )

        def add(nodeid, outcome, reason_code, skip_reason):
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid, file, line, outcome,"
                " reason_code, skip_reason) VALUES ('r1', ?, 't.py', 1, ?, ?, ?)",
                [nodeid, outcome, reason_code, skip_reason],
            )

        add("t.py::s1", "skipped", "skip", "private corpus absent")
        add("t.py::s2", "skipped", "skip", "private corpus absent")
        add("t.py::s3", "skipped", "corpus_absent", None)
        add("t.py::s4", "skipped", "skip", "")
        add("t.py::x1", "skipped", "xfail", KNOWN_XFAIL)
        add("t.py::x2", "skipped", "xfail", None)
        add("t.py::p1", "passed", "ok", None)

        md = reports.run_report("skip-census", conn=conn)
    finally:
        conn.close()
    rows = {
        cells[2]: cells
        for cells in (_cells(ln) for ln in md.splitlines())
        if len(cells) == 6 and cells[0] == "suite"
    }
    assert rows["private corpus absent"][3:] == ["2", "0", "2"]
    assert rows["corpus_absent"][3:] == ["1", "0", "1"]
    assert rows["skip"][3:] == ["1", "0", "1"]
    assert rows[KNOWN_XFAIL][3:] == ["0", "1", "1"]
    assert rows["xfail"][3:] == ["0", "1", "1"]
