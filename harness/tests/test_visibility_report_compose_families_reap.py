"""A reaped-and-rerun compose job is one compose job in the `compose-families` window.

A job reaped while running keeps its `job_id` and runs again, so the lake can hold two
`compose` spans for one job: the crashed attempt's flushed row and the rerun's. The report
keys a compose job by `job_id` and keeps that job's latest `compose` span, so the job's
family rows join once and the window median counts the job once. The window, the median and
the ordering themselves are `test_visibility_report_compose_families.py`.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "harness" / "bin"))

from tdt_test_visibility import reports  # noqa: E402

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
seed_conn = _seedutil.seed_conn

REPORT = "compose-families"


def _span(conn, job_id: str, stage: str, duration_ms: int, *, at: int) -> None:
    insert_row(
        conn,
        "spans",
        job_id=job_id,
        stage=stage,
        duration_ms=duration_ms,
        outcome="ok",
        source_id="",
        ended_unix_ms=at,
    )


def test_a_job_with_two_compose_spans_is_one_compose_job(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "twice.duckdb")
    try:
        # Same job id: the crashed attempt flushed at 100 (900 ms), the rerun ended at 200 (500 ms).
        _span(conn, "1", "compose", 900, at=100)
        _span(conn, "1", "compose", 500, at=200)
        _span(conn, "1", "compose.templates", 300, at=200)
        md = reports.run_report(REPORT, conn=conn, params={"runs_window": 2})
    finally:
        conn.close()
    # One job in the window, its latest compose span (500 ms): n=1, 300 / 500 = 60 %.
    assert [line for line in md.splitlines() if line.startswith("| compose.")] == [
        "| compose.templates | 1 | 300 | 300 | 60 |"
    ]
