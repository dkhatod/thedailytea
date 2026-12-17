"""The run windows must pick test-bearing runs, not receipt rows — and the wall they ran.

A receipt row (`lake_receipts.STAGE = 'receipt'`) is one guarded command with **no**
per-test rows. The lake held 1 393 of them against 28 real runs on 16 Dec 2026, so every
report whose window took the newest N rows of `runs` before joining `test_results` picked
receipts and answered `0 rows matched` — `slow`, `regressions`, `flakes`, `near-timeout`,
`file-budget`, `skip-census`, `env-attributed`, `parameter-flips` and `route-risk` all read
empty while `test_results` held 143 612 rows. The same bug put receipts inside
`hermeticity`, falsified `mttr` (a later receipt "carried no test with the signature", so
every red read resolved) and inflated `mttc`'s run count.

The one rule lives in `reports_sql/_shared.py` (`TEST_RUNS`); the first test is the
falsifier that it is defined nowhere else and applies to every window that reads runs for
test results. The rest are seeded-lake falsifiers: one newer receipt must not hide an older
test-bearing run from any of them.
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import reports  # noqa: E402

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
seed_conn = _seedutil.seed_conn
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
insert_result = _seedutil.insert_result

#: Every report whose window picks runs for test results: the one rule must be in each.
WINDOW_REPORTS = (
    "slow",
    "regressions",
    "near-timeout",
    "file-budget",
    "flakes",
    "skip-census",
    "env-attributed",
    "parameter-flips",
    "hermeticity",
    "mttr",
    "mttc",
    "route-risk",
    "suite-wall",
    "selection-cost",
)

MODAL = '{"workers": 4}'
OTHER = '{"workers": 8}'


def _result(conn: duckdb.DuckDBPyConnection, run_id: str, nodeid: str, **over: object) -> None:
    row: dict[str, object] = {
        "run_id": run_id,
        "nodeid": nodeid,
        "file": nodeid.split("::")[0],
        "line": 1,
        "outcome": "passed",
        "reason_code": "ok",
        "signature": None,
        "setup_ms": 1,
        "call_ms": 1,
        "teardown_ms": 1,
        "total_ms": 100,
        "total_us": 100_000,
        "attempt": 1,
        "skip_reason": None,
    }
    row.update(over)
    insert_result(conn, **row)


@pytest.fixture()
def windowed_lake(tmp_path: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    """Three test-bearing runs (t0-t2) plus two newer receipt rows (rc1, rc2)."""
    conn = seed_conn(tmp_path / "windowed.duckdb")
    for run_id, day, params, corpus in (
        ("t0", 2025_1230, MODAL, True),
        ("t1", 2025_1231, MODAL, True),
        ("t2", 2026_0101, OTHER, False),
    ):
        started = f"{str(day)[:4]}-{str(day)[4:6]}-{str(day)[6:]}T10:00:00"
        insert_run(
            conn,
            run_id=run_id,
            started_at=started,
            finished_at=started.replace("T10:00:00", "T10:01:30"),
            stage="verify-fast",
            exit_code=0,
            verdict="green",
            passed=10,
            failed=1,
            skipped=1,
            xfail=0,
            host="host-a",
        )
        insert_row(
            conn,
            "env_snapshots",
            run_id=run_id,
            python_version="3.13.0",
            pillow_version="10.0",
            platform="macos",
            corpus_present=corpus,
            model_files_present=True,
            parameters=params,
            extra="{}",
        )
    # The test rows: slow and near-timeout in t1/t2, a regression in t2, a flake across
    # t1/t2, a skip, an env-correlated failure, parameter-only failure, and one red that is
    # still broken in the latest test run (mttr must read it as unresolved, not "resolved"
    # by a later receipt).
    for run_id in ("t0", "t1"):
        _result(conn, run_id, "test_slow.py::test_slow", total_ms=4000, total_us=4_000_000)
        _result(conn, run_id, "test_reg.py::test_reg", total_ms=100, total_us=100_000)
        _result(conn, run_id, "test_hang.py::test_hang", total_ms=100, total_us=100_000)
        _result(conn, run_id, "test_env.py::test_env", total_ms=300, total_us=300_000)
        _result(
            conn, run_id, "test_skip.py::test_skip", outcome="skipped", reason_code="corpus_absent"
        )
        _result(conn, run_id, "test_param.py::test_param", total_ms=150, total_us=150_000)
        _result(conn, run_id, "test_active.py::test_active", total_ms=200, total_us=200_000)
        _result(
            conn,
            run_id,
            "test_flake.py::test_flaky",
            outcome="failed" if run_id == "t1" else "passed",
            signature="sig-flaky" if run_id == "t1" else None,
            total_ms=200,
            total_us=200_000,
        )
    _result(conn, "t2", "test_slow.py::test_slow", total_ms=5000, total_us=5_000_000)
    _result(conn, "t2", "test_reg.py::test_reg", total_ms=1000, total_us=1_000_000)
    _result(conn, "t2", "test_hang.py::test_hang", total_ms=250_000, total_us=250_000_000)
    _result(conn, "t2", "test_env.py::test_env", outcome="failed", total_ms=300, total_us=300_000)
    _result(conn, "t2", "test_skip.py::test_skip", outcome="skipped", reason_code="corpus_absent")
    _result(
        conn,
        "t2",
        "test_param.py::test_param",
        outcome="failed",
        signature="sig-param",
        total_ms=150,
        total_us=150_000,
    )
    _result(conn, "t2", "test_active.py::test_active", outcome="failed", signature="sig-active")
    _result(
        conn,
        "t2",
        "test_flake.py::test_flaky",
        outcome="passed",
        total_ms=200,
        total_us=200_000,
    )
    # route-risk's failure join: one failing nodeid in t2 covered by one handler file.
    _result(
        conn,
        "t2",
        "backend/tests/test_items.py::test_items",
        file="backend/tests/test_items.py",
        outcome="failed",
        signature="sig-items",
    )
    insert_row(
        conn,
        "test_coverage",
        run_id="t2",
        nodeid="backend/tests/test_items.py::test_items",
        source_file="backend/app/items.py",
        line_ranges=[1, 4],
        sha="c0ffee",
        runner="pytest",
    )
    insert_row(
        conn, "route_owners", route="/items", method="GET", source_file="backend/app/items.py"
    )
    insert_row(
        conn,
        "product_spans",
        span_id="span-1",
        method="GET",
        route="/items",
        status=200,
        duration_ms=300.0,
        query_count=1,
        rows_returned=10,
        response_bytes=100,
        ended_unix_ms=1000,
    )
    # Two newer receipt rows: a guarded command, no per-test rows.
    for run_id, stamp in (("rc1", "2026-01-02T10:00:00"), ("rc2", "2026-01-03T10:00:00")):
        insert_run(
            conn,
            run_id=run_id,
            started_at=stamp,
            finished_at=stamp.replace("T10:00:00", "T10:00:05"),
            stage="receipt",
            exit_code=0,
            verdict="receipt",
            passed=None,
            failed=None,
            skipped=None,
            xfail=None,
            host=None,
        )
        insert_row(
            conn,
            "env_snapshots",
            run_id=run_id,
            parameters="{}",
            extra='{"cmd": "make tests FILES=test_x.py"}',
        )
    yield conn
    conn.close()


def _rows(md: str) -> list[list[str]]:
    """The table's data cells, header excluded."""
    lines = [ln for ln in md.splitlines() if ln.startswith("|")]
    return [[cell.strip() for cell in ln.strip("|").split("|")] for ln in lines[2:]]


def test_the_receipt_exclusion_has_one_owner_and_every_window_applies_it() -> None:
    """One rule in `_shared.py`; a copy in a spec is drift and the next window misses it."""
    from tdt_test_visibility import reports_sql

    pkg = Path(reports_sql.__file__).parent
    sources = {path.name: path.read_text(encoding="utf-8") for path in pkg.glob("*.py")}
    marker = "stage IS DISTINCT FROM 'receipt'"
    holders = sorted(name for name, text in sources.items() if marker in text)
    assert holders == ["_shared.py"], f"{marker} is defined outside _shared.py: {holders}"
    missing = sorted(
        name for name in WINDOW_REPORTS if marker not in reports.REPORTS[name].sql_template
    )
    assert missing == [], f"run-window report(s) without the receipt exclusion: {missing}"


def test_slow_picks_the_test_run_under_a_newer_receipt(
    windowed_lake: duckdb.DuckDBPyConnection,
) -> None:
    md = reports.run_report("slow", conn=windowed_lake, params={"runs_window": 1})
    rows = _rows(md)
    assert rows, md
    assert any("test_slow.py::test_slow" in row[0] for row in rows), md
    assert "0 rows matched" not in md


def test_near_timeout_and_file_budget_under_a_newer_receipt(
    windowed_lake: duckdb.DuckDBPyConnection,
) -> None:
    timed = _rows(reports.run_report("near-timeout", conn=windowed_lake, params={"runs_window": 1}))
    assert [row[0] for row in timed] == ["test_hang.py::test_hang"], timed
    files = _rows(reports.run_report("file-budget", conn=windowed_lake, params={"runs_window": 1}))
    assert files and "test_slow.py" in [row[0] for row in files], files


def test_regressions_and_flakes_skip_receipt_rows(
    windowed_lake: duckdb.DuckDBPyConnection,
) -> None:
    reg = _rows(reports.run_report("regressions", conn=windowed_lake, params={"runs_window": 3}))
    assert "test_reg.py::test_reg" in [row[0] for row in reg], reg
    flaky = _rows(reports.run_report("flakes", conn=windowed_lake, params={"runs_window": 2}))
    assert "test_flake.py::test_flaky" in [row[0] for row in flaky], flaky


def test_skip_census_env_attributed_and_parameter_flips_under_a_newer_receipt(
    windowed_lake: duckdb.DuckDBPyConnection,
) -> None:
    skips = _rows(reports.run_report("skip-census", conn=windowed_lake, params={"runs_window": 2}))
    assert skips and any(row[2] == "corpus_absent" for row in skips), skips
    env = _rows(reports.run_report("env-attributed", conn=windowed_lake, params={"runs_window": 2}))
    assert env and any(row[1] == "false" and row[3] != "0" for row in env), env
    flips = _rows(
        reports.run_report("parameter-flips", conn=windowed_lake, params={"runs_window": 2})
    )
    assert "test_param.py::test_param" in [row[0] for row in flips], flips


def test_hermeticity_mttr_and_mttc_never_count_a_receipt(
    windowed_lake: duckdb.DuckDBPyConnection,
) -> None:
    herm = _rows(reports.run_report("hermeticity", conn=windowed_lake, params={"runs_window": 5}))
    ids = [row[0] for row in herm]
    assert ids == ["t0", "t1", "t2"], ids
    assert not any(run_id.startswith("receipt-") or run_id.startswith("rc") for run_id in ids)
    mttr = _rows(reports.run_report("mttr", conn=windowed_lake))
    active = [row for row in mttr if row[0] == "sig-active"]
    assert active and active[0][3] == "unresolved", mttr
    mttc = _rows(reports.run_report("mttc", conn=windowed_lake))
    total = next(row for row in mttc if row[0] == "all")
    assert total[-1] == "3", total  # runs_in_lake: the three test-bearing runs only


def test_route_risk_failures_count_the_test_run_not_a_newer_receipt(
    windowed_lake: duckdb.DuckDBPyConnection,
) -> None:
    rows = _rows(reports.run_report("route-risk", conn=windowed_lake, params={"runs_window": 1}))
    route = next(row for row in rows if row[0] == "/items")
    assert route[-2] == "1", rows  # failures column; 0 while the window picked a receipt


def test_suite_wall_reports_each_test_run_against_the_constant_budget(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "wall.duckdb")
    try:
        for run_id, start, finish, results in (
            ("w-slow", "2026-01-01T10:00:00", "2026-01-01T10:11:40", 2),
            ("w-ok", "2026-01-02T10:00:00", "2026-01-02T10:02:00", 2),
        ):
            insert_run(
                conn,
                run_id=run_id,
                started_at=start,
                finished_at=finish,
                stage="verify-fast",
                exit_code=0,
                verdict="green",
            )
            for i in range(results):
                _result(conn, run_id, f"test_{run_id}.py::test_{i}")
        insert_run(
            conn,
            run_id="rc-late",
            started_at="2026-01-03T10:00:00",
            finished_at="2026-01-03T10:00:01",
            stage="receipt",
            exit_code=0,
            verdict="receipt",
        )
        md = reports.run_report("suite-wall", conn=conn)
    finally:
        conn.close()
    rows = _rows(md)
    by_id = {row[0]: row for row in rows}
    assert set(by_id) == {"w-slow", "w-ok"}, rows
    assert by_id["w-slow"][3] == "700" and by_id["w-slow"][5] == "BREACH", by_id["w-slow"]
    assert by_id["w-ok"][3] == "120" and by_id["w-ok"][5] == "within budget", by_id["w-ok"]
    assert by_id["w-slow"][6] == "2", by_id["w-slow"]  # result count beside the wall


def test_suite_wall_empty_page_says_nothing_was_measured() -> None:
    conn = seed_conn()
    try:
        md = reports.run_report("suite-wall", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert reports.EMPTY_NOTES["suite-wall"] in md
