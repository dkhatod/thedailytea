"""Seeded-lake falsifiers for the `compose-families` report.

The report answers which family inside one compose job costs the most: the last N compose
jobs (a compose job is a `spans` row with stage `compose`), each `compose.*` family joined to
that job's `compose` span, with n / median / p95 and share % of the window's compose median,
worst first.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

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
insert_row = _seedutil.insert_row
seed_conn = _seedutil.seed_conn

REPORT = "compose-families"


def _span(conn, job_id: str, stage: str, duration_ms: int, *, at: int, outcome="ok") -> None:
    insert_row(
        conn,
        "spans",
        job_id=job_id,
        stage=stage,
        duration_ms=duration_ms,
        outcome=outcome,
        source_id="",
        ended_unix_ms=at,
    )


def _table_rows(markdown: str) -> list[list[str]]:
    rows = []
    for line in markdown.splitlines():
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        cells = [cell.strip().replace("\\|", "|") for cell in line.strip("|").split("|")]
        rows.append(cells)
    return rows[1:]


def test_the_report_is_registered_with_a_catalogue_absence_line() -> None:
    assert REPORT in reports.REPORTS
    assert REPORT in reports.EMPTY_NOTES
    assert "compose" in reports.EMPTY_NOTES[REPORT].lower()


@pytest.fixture()
def families_conn(tmp_path: Path):
    """Three compose jobs; the newest two are the default window when `runs_window=2`.

    job 3 (newest): compose 1000 ms; templates 500, arrangements 200, critic 100,
    facts 50 hidden from the window? no — facts 50, plus `compose.settle_pinned` 150.
    job 2: compose 600 ms; templates 300, arrangements 240, critic 60.
    job 1 (oldest): compose 900 ms; templates 900 — outside a 2-job window.
    """
    conn = seed_conn(tmp_path / "families.duckdb")
    _span(conn, "1", "compose", 900, at=100)
    _span(conn, "1", "compose.templates", 900, at=100)
    _span(conn, "2", "compose", 600, at=200)
    for stage, ms in (
        ("compose.templates", 300),
        ("compose.arrangements", 240),
        ("compose.critic", 60),
    ):
        _span(conn, "2", stage, ms, at=200)
    _span(conn, "3", "compose", 1000, at=300)
    for stage, ms in (
        ("compose.templates", 500),
        ("compose.arrangements", 200),
        ("compose.critic", 100),
        ("compose.facts", 50),
    ):
        _span(conn, "3", stage, ms, at=300)
    # Not a compose job: a family span with no `compose` base span joins to no window job.
    _span(conn, "9", "compose.templates", 9999, at=400)
    yield conn
    conn.close()


def test_compose_families_window_median_p95_share_and_order(families_conn) -> None:
    md = reports.run_report(REPORT, conn=families_conn, params={"runs_window": 2})
    rows = _table_rows(md)
    # Worst median first: templates (400) > arrangements (220) > critic (80) > facts (50).
    assert [row[0] for row in rows] == [
        "compose.templates",
        "compose.arrangements",
        "compose.critic",
        "compose.facts",
    ]
    by_stage = {row[0]: row for row in rows}
    # Window = jobs 3 and 2: compose median is median(1000, 600) = 800.
    assert by_stage["compose.templates"][1:] == ["2", "400", "490", "50"]  # 400 / 800 = 50 %
    assert by_stage["compose.arrangements"][1:] == ["2", "220", "238", "27.5"]
    assert by_stage["compose.critic"][1:] == ["2", "80", "98", "10"]
    # facts ran in one of the two jobs only: n=1, its own p95 is its value.
    assert by_stage["compose.facts"][1:] == ["1", "50", "50", "6.3"]
    assert "9999" not in md, "a family with no compose job is outside the window"


def test_a_job_with_two_compose_spans_is_one_compose_job(tmp_path: Path) -> None:
    """A reaped-and-rerun job keeps its id; its two compose spans are one job, not two."""
    conn = seed_conn(tmp_path / "twice.duckdb")
    try:
        # Same job id, crashed attempt flushed at 100 (900 ms), rerun at 200 (500 ms).
        _span(conn, "1", "compose", 900, at=100)
        _span(conn, "1", "compose", 500, at=200)
        _span(conn, "1", "compose.templates", 300, at=200)
        md = reports.run_report(REPORT, conn=conn, params={"runs_window": 2})
    finally:
        conn.close()
    rows = _table_rows(md)
    # One job in the window (its latest compose span, 500 ms): n=1, 300 / 500 = 60 %.
    assert rows == [["compose.templates", "1", "300", "300", "60"]]


def test_compose_families_empty_lake_says_why(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        md = reports.run_report(REPORT, conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert reports.EMPTY_NOTES[REPORT] in md
