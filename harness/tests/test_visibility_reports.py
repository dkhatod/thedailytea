"""Seeded-lake falsifiers for the canned visibility reports.

Seeds a throwaway DuckDB lake via the shared ``seedutil`` path (13 runs) reproducing a slow test, a
regression, a flake, a 3x signature, corpus-reason skips, an env-flag-correlated failure,
parameter-only failures, order dependence, cache spans and an untrustworthy run — then asserts every
report's markdown names the expected nodeid/signature/count. Also covers the ``run_sql`` guard and
the missing-lake graceful path.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

import tdt_test_visibility as _pkg  # noqa: E402
from tdt_test_visibility import reports  # noqa: E402

# Shared lake seeding, loaded by path: pytest's importlib mode never puts this directory on sys.path
# (see test_schemathesis_app.py). The schema comes from lake.ensure_schema — never a hand-copied DDL
# here.
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
ensure_schema = _seedutil.ensure_schema
insert_result = _seedutil.insert_result
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

LAKE_KEY = f"{_pkg.__name__}.lake"

MODAL_PARAMETERS = '{"corpus": true, "workers": 4}'
FLAKE_SIG = "sig-flake-001"
CORPUS_SIG = "sig-corpus-001"
CORPUS_SIG_2 = "sig-corpus-002"
PARAMETER_SIG = "sig-parameter-001"
ORDER_SIG = "sig-order-001"
COFAIL_SIG = "sig-order-002"
ACTIVE_SIG = "sig-active-001"

# run_id -> (day, stage, host, corpus_present, parameters)
RUNS = {
    "r01": (1, "suite", "mac", True, MODAL_PARAMETERS),
    "r02": (2, "suite", "mac", False, MODAL_PARAMETERS),
    "r03": (3, "suite", "mac", True, MODAL_PARAMETERS),
    "r04": (4, "suite", "mac", True, MODAL_PARAMETERS),
    "r05": (5, "suite", "mac", False, MODAL_PARAMETERS),
    "r06": (6, "suite", "mac", True, MODAL_PARAMETERS),
    "r07": (7, "suite", "mac", True, MODAL_PARAMETERS),
    "r08": (8, "suite", "mac", True, MODAL_PARAMETERS),
    "r09": (9, "suite", "mac", True, MODAL_PARAMETERS),
    "r10": (10, "suite", "mac", True, MODAL_PARAMETERS),
    "r11": (11, "suite", "ci", True, '{"corpus": true, "workers": 8}'),
    "r12": (12, "alone", "mac", True, MODAL_PARAMETERS),
    "r13": (13, "suite", "mac", True, MODAL_PARAMETERS),
}
RUN_IDS = [f"r{i:02d}" for i in range(1, 14)]


def _seed(conn: duckdb.DuckDBPyConnection) -> None:
    ensure_schema(conn)
    results: list[dict[str, Any]] = []

    def add(
        run_id: str,
        nodeid: str,
        outcome: str,
        total_ms: float,
        reason: str = "ok",
        signature: str | None = None,
    ) -> None:
        results.append(
            {
                "run_id": run_id,
                "nodeid": nodeid,
                "file": nodeid.split("::")[0],
                "line": 1,
                "outcome": outcome,
                "reason_code": reason,
                "signature": signature,
                "setup_ms": total_ms * 0.1,
                "call_ms": total_ms * 0.8,
                "teardown_ms": total_ms * 0.1,
                "total_ms": total_ms,
                "attempt": 1,
            }
        )

    def every(nodeid: str, total: float, **overrides: object) -> None:
        # overrides: run_id -> (outcome, total_ms, reason, signature)
        for run_id in RUN_IDS:
            outcome, ms, reason, sig = overrides.get(  # type: ignore[assignment]
                run_id, ("passed", total, "ok", None)
            )
            add(run_id, nodeid, outcome, float(ms), str(reason), sig)  # type: ignore[arg-type]

    every(
        "test_slow.py::test_slow",
        9000.0,
        r11=("passed", 9500.0, "ok", None),
        r12=("passed", 9200.0, "ok", None),
        r13=("passed", 9800.0, "ok", None),
    )
    every("test_slow.py::test_regressed", 100.0, r13=("passed", 1000.0, "ok", None))
    every("test_stable.py::test_stable", 500.0)
    every("test_timeout.py::test_almost_hangs", 100.0, r13=("passed", 250000.0, "ok", None))
    every(
        "test_flake.py::test_flaky",
        200.0,
        r02=("failed", 200.0, "assertion", FLAKE_SIG),
        r11=("failed", 200.0, "assertion", FLAKE_SIG),
    )
    every("test_flake.py::test_flaky_twin", 200.0, r04=("failed", 200.0, "assertion", FLAKE_SIG))
    every(
        "test_env.py::test_needs_corpus",
        300.0,
        r02=("failed", 300.0, "assertion", CORPUS_SIG),
        r05=("failed", 300.0, "assertion", CORPUS_SIG),
    )
    every(
        "test_other.py::test_corpus_too",
        300.0,
        r02=("failed", 300.0, "assertion", CORPUS_SIG_2),
        r05=("failed", 300.0, "assertion", CORPUS_SIG_2),
    )
    every(
        "test_parameter.py::test_workers_sensitive",
        150.0,
        r11=("failed", 150.0, "assertion", PARAMETER_SIG),
    )
    every("test_order.py::test_polluted", 250.0, r03=("failed", 250.0, "assertion", ORDER_SIG))
    every("test_order.py::test_cofail", 250.0, r03=("failed", 250.0, "assertion", COFAIL_SIG))
    every(
        "test_active.py::test_still_broken", 400.0, r13=("failed", 400.0, "assertion", ACTIVE_SIG)
    )
    every(
        "test_corpus.py::test_corpus_feature",
        100.0,
        r02=("skipped", 0.0, "corpus_absent", None),
        r05=("skipped", 0.0, "corpus_absent", None),
    )
    every(
        "test_skip.py::test_always_skip",
        0.0,
        **dict.fromkeys(RUN_IDS, ("skipped", 0.0, "skip", None)),
    )
    every(
        "test_xfail.py::test_known",
        50.0,
        **dict.fromkeys(RUN_IDS, ("skipped", 50.0, "xfail", None)),
    )

    for row in results:
        insert_result(conn, **row)

    counts: dict[str, dict[str, int]] = {
        rid: {"passed": 0, "failed": 0, "skipped": 0} for rid in RUN_IDS
    }
    for row in results:
        run_counts = counts[row["run_id"]]
        run_counts[row["outcome"]] = run_counts.get(row["outcome"], 0) + 1

    for rid in RUN_IDS:
        day, stage, host, corpus, parameters = RUNS[rid]
        c = counts[rid]
        started = f"2026-01-{day:02d}T09:00:00"
        untrustworthy = rid == "r13"  # no finish, exit 0 despite failures
        insert_run(
            conn,
            run_id=rid,
            started_at=started,
            finished_at=None if untrustworthy else f"2026-01-{day:02d}T09:05:00",
            stage=stage,
            exit_code=0 if untrustworthy else (1 if c["failed"] else 0),
            verdict="untrustworthy" if untrustworthy else "trustworthy",
            passed=c["passed"],
            failed=c["failed"],
            skipped=c["skipped"],
            xfail=1,
            host=host,
        )
        insert_row(
            conn,
            "env_snapshots",
            run_id=rid,
            python_version="3.13.0",
            pillow_version="10.0",
            platform="macos",
            corpus_present=corpus,
            model_files_present=True,
            parameters=parameters,
            extra="{}",
        )
        sha = "abc1234deadbeef" if rid == "r02" else f"commit{day:05d}"
        subject = "seed the flake" if rid == "r02" else f"change {day}"
        insert_row(
            conn,
            "git_snapshots",
            run_id=rid,
            sha=sha,
            branch="main",
            dirty=False,
            subject=subject,
            committed_at=f"2026-01-{day:02d}T08:00:00",
        )

    for signature, normalized, sample, first_run, last_run, seen_count in (
        (FLAKE_SIG, "flake assertion", "assert False", "r02", "r11", 3),
        (CORPUS_SIG, "corpus missing", "corpus absent", "r02", "r05", 2),
        (CORPUS_SIG_2, "corpus missing", "corpus absent too", "r02", "r05", 2),
        (PARAMETER_SIG, "workers sensitive", "worker boom", "r11", "r11", 1),
        (ORDER_SIG, "polluted state", "polluted", "r03", "r03", 1),
        (COFAIL_SIG, "co failure", "cofail", "r03", "r03", 1),
        (ACTIVE_SIG, "still broken", "broken", "r13", "r13", 1),
    ):
        insert_row(
            conn,
            "signatures",
            signature=signature,
            normalized=normalized,
            sample=sample,
            first_run=first_run,
            last_run=last_run,
            seen_count=seen_count,
        )
    for job_id, stage, duration_ms, outcome, source_id, ended_unix_ms in (
        ("job1", "collect", 120.0, "ok", "src1", 1000),
        ("job1", "collect", 130.0, "ok", "src1", 2000),
        ("job1", "cache", 30.0, "hit", "src1", 3000),
        ("job1", "cache", 40.0, "hit", "src1", 4000),
        ("job1", "cache", 900.0, "miss", "src1", 5000),
        ("job1", "pytest", 5000.0, "passed", "src1", 6000),
    ):
        insert_row(
            conn,
            "spans",
            job_id=job_id,
            stage=stage,
            duration_ms=duration_ms,
            outcome=outcome,
            source_id=source_id,
            ended_unix_ms=ended_unix_ms,
        )


@pytest.fixture()
def lake_db(tmp_path: Path) -> Iterator[Path]:
    path = tmp_path / "lake.duckdb"
    conn = seed_conn(path)
    try:
        _seed(conn)
    finally:
        conn.close()
    yield path


@pytest.fixture()
def conn(lake_db: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    opened = duckdb.connect(str(lake_db), read_only=True)
    try:
        yield opened
    finally:
        opened.close()


@pytest.fixture()
def fake_lake(monkeypatch: pytest.MonkeyPatch, lake_db: Path) -> types.ModuleType:
    module = types.ModuleType(f"{reports.__package__}.lake")
    module.lake_path = lambda: str(lake_db)  # type: ignore[attr-defined]
    module.connect = (  # type: ignore[attr-defined]
        lambda read_only=False: duckdb.connect(str(lake_db), read_only=read_only)
    )
    monkeypatch.setitem(sys.modules, LAKE_KEY, module)
    monkeypatch.setattr(_pkg, "lake", module, raising=False)
    return module


def test_slow_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("slow", conn=conn)
    assert "test_slow.py::test_slow" in md
    assert "p95_ms" in md


def test_slow_report_orders_sub_ms_tests_by_total_us() -> None:
    # Both tests truncate to total_ms=0; only total_us (400 vs 900) separates them, so the slow
    # report must rank the 900 µs test first at 0.9 ms.
    conn = seed_conn()
    try:
        insert_run(
            conn,
            run_id="r1",
            started_at="2026-01-01T09:00:00",
            finished_at=None,
            stage="suite",
            exit_code=0,
            verdict="green",
            passed=2,
            failed=0,
            skipped=0,
            xfail=0,
            host="mac",
        )
        for nodeid, total_us in (
            ("test_fast.py::test_400us", 400),
            ("test_fast.py::test_900us", 900),
        ):
            insert_result(
                conn,
                run_id="r1",
                nodeid=nodeid,
                file="test_fast.py",
                line=1,
                outcome="passed",
                reason_code="ok",
                total_ms=0,
                total_us=total_us,
                attempt=1,
            )
        md = reports.run_report("slow", conn=conn)
    finally:
        conn.close()
    lines = md.splitlines()
    row_900 = next(i for i, line in enumerate(lines) if "| test_fast.py::test_900us" in line)
    row_400 = next(i for i, line in enumerate(lines) if "| test_fast.py::test_400us" in line)
    assert row_900 < row_400
    assert "0.9" in lines[row_900]
    assert "0.4" in lines[row_400]


def test_regression_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("regressions", conn=conn)
    assert "test_slow.py::test_regressed" in md
    assert "1000" in md  # current median in the latest run


def test_near_timeout_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("near-timeout", conn=conn)
    assert "test_timeout.py::test_almost_hangs" in md
    assert "250000" in md
    assert "50000" in md  # margin to the assumed 300 s cap


def test_file_budget_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("file-budget", conn=conn)
    assert "test_timeout.py" in md
    assert "share_pct" in md


def test_compose_stages_and_cache(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("compose-stages", conn=conn)
    assert "collect" in md and "cache" in md and "ok:2" in md
    cache = reports.run_report("cache-hit", conn=conn)
    assert "hit" in cache and "miss" in cache


def test_flakes_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("flakes", conn=conn)
    assert "test_flake.py::test_flaky" in md
    assert "| 11 | 2 |" in md  # 11 passes, 2 failures


def test_order_dependent_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("order-dependent", conn=conn)
    assert "test_order.py::test_polluted" in md
    assert "test_order.py::test_cofail" in md  # co-failing polluter candidate


def test_signatures_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("signatures", conn=conn)
    assert FLAKE_SIG in md
    assert "test_flake.py::test_flaky" in md
    assert "| 3 |" in md  # seen 3x (flaky r02/r11 + twin r04)


def test_skip_census_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("skip-census", conn=conn)
    assert "corpus_absent" in md
    assert "xfail" in md


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def test_env_attributed_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("env-attributed", conn=conn)
    assert "corpus_present" in md
    assert "test_env" not in md  # aggregate buckets, not per-test rows
    rows = [_cells(ln) for ln in md.splitlines() if ln.startswith("| corpus_present |")]
    by_bucket = {r[1]: r for r in rows}
    # corpus absent only in r02+r05: 5 failures there vs 5 across 11 other runs.
    assert by_bucket["false"][3] == "5"
    assert float(by_bucket["false"][4]) > float(by_bucket["true"][4])


def test_parameter_flips_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("parameter-flips", conn=conn)
    assert "test_parameter.py::test_workers_sensitive" in md
    assert "workers" in md


def test_hermeticity_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("hermeticity", conn=conn)
    assert "r02" in md and "r05" in md
    r02 = _cells(next(ln for ln in md.splitlines() if ln.startswith("| r02 |")))
    # skips=2 (corpus_feature + always_skip), ambient_skips=1 (corpus_absent)
    assert r02[4] == "2" and r02[5] == "1"


def test_never_failing_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("never-failing", conn=conn)
    assert "test_stable.py::test_stable" in md
    assert "test_flake.py::test_flaky" not in md


def test_first_seen_and_mttr(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("first-seen", conn=conn)
    assert FLAKE_SIG in md and "abc1234deadbeef" in md and "seed the flake" in md
    mttr = reports.run_report("mttr", conn=conn)
    assert ORDER_SIG in mttr and "resolved" in mttr
    assert ACTIVE_SIG in mttr and "unresolved" in mttr


def test_dup_coverage_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("dup-coverage", conn=conn)
    assert FLAKE_SIG in md  # same file+signature, two nodeids
    assert "corpus missing" in md  # same normalized signature across files


def test_run_health_report(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("run-health", conn=conn)
    assert "r13" in md and "untrustworthy" in md
    assert "missing finished_at" in md


def test_unknown_report_lists_available(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("nope", conn=conn)
    assert "slow" in md and "run-health" in md


def test_params_limit_and_window(conn: duckdb.DuckDBPyConnection) -> None:
    md = reports.run_report("slow", conn=conn, params={"limit": 1})
    data_rows = [ln for ln in md.splitlines() if ln.startswith("| test_")]
    assert len(data_rows) == 1


def test_run_report_via_real_lake_module(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    lake_mod = pytest.importorskip(f"{_pkg.__name__}.lake")
    monkeypatch.setitem(sys.modules, LAKE_KEY, lake_mod)
    monkeypatch.setattr(_pkg, "lake", lake_mod, raising=False)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "home" / "runs"))
    db_path = Path(lake_mod.lake_path())
    db_path.parent.mkdir(parents=True, exist_ok=True)
    seeded = seed_conn(db_path)
    try:
        _seed(seeded)
    finally:
        seeded.close()
    md = reports.run_report("slow")
    assert "test_slow.py::test_slow" in md


def test_list_reports() -> None:
    md = reports.list_reports()
    assert "slow" in md and "order-dependent" in md and "run-health" in md
    assert "observe report" in md and "observe sql" in md
    assert {
        "cache-hit",
        "compose-stages",
        "desk-debt",
        "dup-coverage",
        "env-attributed",
        "error-budget",
        "file-budget",
        "first-seen",
        "flakes",
        "hermeticity",
        "parameter-flips",
        "mttr",
        "near-timeout",
        "never-failing",
        "order-dependent",
        "regressions",
        "run-health",
        "signatures",
        "skip-census",
        "slow",
    } <= set(reports.REPORTS)  # additions welcome; removals regress


def test_run_sql_valid(fake_lake: types.ModuleType) -> None:
    md = reports.run_sql("SELECT count(*) AS n FROM runs")
    assert "| 13 |" in md


def test_run_sql_via_monkeypatched_lake_path(
    monkeypatch: pytest.MonkeyPatch, lake_db: Path
) -> None:
    monkeypatch.setattr(reports, "lake_path", lambda: str(lake_db))
    md = reports.run_sql("SELECT stage FROM runs WHERE run_id = 'r12'")
    assert "alone" in md


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM runs",
        "DROP TABLE runs",
        "SELECT 1; SELECT 2",
        "ATTACH 'evil.duckdb'",
        "COPY runs TO 'out.csv'",
        "UPDATE runs SET verdict = 'x'",
        "WITH gone AS (DELETE FROM runs RETURNING *) SELECT * FROM gone",
        "INSERT INTO runs VALUES ('x')",
    ],
)
def test_run_sql_rejects_destructive(fake_lake: types.ModuleType, query: str) -> None:
    md = reports.run_sql(query)
    assert "rejected" in md.lower()


def test_run_sql_escapes_pipes(fake_lake: types.ModuleType) -> None:
    md = reports.run_sql("SELECT 'a|b' AS cell")
    assert "a\\|b" in md


def test_missing_lake_is_graceful(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_absent = types.ModuleType(LAKE_KEY)
    # lake importable but pointing nowhere: monkeypatch its path too.
    fake_absent.lake_path = lambda: str(tmp_path / "absent.duckdb")  # type: ignore[attr-defined]
    fake_absent.connect = lambda **kw: (_ for _ in ()).throw(  # type: ignore[attr-defined]
        FileNotFoundError("no lake file")
    )
    monkeypatch.setitem(sys.modules, LAKE_KEY, fake_absent)
    monkeypatch.setattr(_pkg, "lake", fake_absent, raising=False)
    md = reports.run_report("slow")
    assert "no lake data yet" in md
    assert "no lake data yet" in reports.run_sql("SELECT 1 AS one")


def test_missing_tables_is_graceful(tmp_path: Path) -> None:
    empty = duckdb.connect(str(tmp_path / "empty.duckdb"))
    try:
        md = reports.run_report("slow", conn=empty)
    finally:
        empty.close()
    assert "no lake data yet" in md


def test_no_lake_module_at_all(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setitem(sys.modules, LAKE_KEY, None)  # block any real lake import
    monkeypatch.setattr(reports, "lake_path", lambda: str(tmp_path / "absent.duckdb"))
    md = reports.run_report("slow")
    assert "no lake data yet" in md
    assert "no lake data yet" in reports.run_sql("SELECT 1 AS one")


def test_run_report_failure_is_named_in_the_takeaway() -> None:
    """F5: a real query failure must not read like an empty lake."""

    class _BoomConn:
        def execute(self, *args: object, **kwargs: object) -> None:
            raise RuntimeError("duckdb double-open")

    md = reports.run_report("slow", conn=_BoomConn())
    takeaway = next(line for line in md.splitlines() if line.startswith("**Takeaway:**"))
    assert "no lake data yet" in takeaway
    assert "RuntimeError" in takeaway and "double-open" in takeaway


def _seed_small_lake(
    path: Path,
    runs: list[tuple[str, int]],
    rows: list[tuple[str, str, str, str, float]],
) -> None:
    conn = seed_conn(path)
    try:
        counts: dict[str, dict[str, int]] = {
            rid: {"passed": 0, "failed": 0, "skipped": 0} for rid, _ in runs
        }
        for run_id, _file, _nodeid, outcome, _ms in rows:
            counts[run_id][outcome] = counts[run_id].get(outcome, 0) + 1
        for run_id, day in runs:
            c = counts[run_id]
            insert_run(
                conn,
                run_id=run_id,
                started_at=f"2026-02-{day:02d}T09:00:00",
                finished_at=f"2026-02-{day:02d}T09:05:00",
                stage="suite",
                exit_code=1 if c["failed"] else 0,
                verdict="trustworthy",
                passed=c["passed"],
                failed=c["failed"],
                skipped=c["skipped"],
                xfail=0,
                host="mac",
            )
        for run_id, file, nodeid, outcome, total in rows:
            reason = "ok" if outcome == "passed" else "assertion" if outcome == "failed" else "skip"
            insert_result(
                conn,
                run_id=run_id,
                nodeid=nodeid,
                file=file,
                line=1,
                outcome=outcome,
                reason_code=reason,
                setup_ms=total * 0.1,
                call_ms=total * 0.8,
                teardown_ms=total * 0.1,
                total_ms=total,
                attempt=1,
            )
    finally:
        conn.close()


def _budget_desk_lake(tmp_path: Path) -> Path:
    runs = [(f"d{i:02d}", i) for i in range(1, 7)]
    durations = {rid: 100.0 if day <= 3 else 300.0 for rid, day in runs}
    alpha = "backend/tests/test_alpha_widget.py"
    beta = "backend/tests/test_beta_clean.py"
    sequences: dict[str, list[str]] = {
        f"{alpha}::test_alpha_flaky_one": ["passed", "failed"] + ["passed"] * 4,
        f"{alpha}::test_alpha_flaky_two": ["failed", "passed"] * 3,
        f"{alpha}::test_alpha_broken": ["failed"] * 6,
        f"{alpha}::test_alpha_stable": ["passed"] * 6,
        f"{beta}::test_beta_ok_one": ["passed"] * 6,
        f"{beta}::test_beta_ok_two": ["passed"] * 5 + ["skipped"],
        f"{beta}::test_beta_ok_three": ["passed"] * 6,
        "standalone.py::test_solo": ["passed"] * 6,
    }
    rows: list[tuple[str, str, str, str, float]] = []
    for idx, (run_id, _day) in enumerate(runs):
        for nodeid, seq in sequences.items():
            rows.append((run_id, nodeid.split("::")[0], nodeid, seq[idx], durations[run_id]))
    path = tmp_path / "budget.duckdb"
    _seed_small_lake(path, runs, rows)
    return path


def _budget_row(md: str, metric: str) -> list[str]:
    return _cells(next(ln for ln in md.splitlines() if ln.startswith(f"| {metric} |")))


def test_error_budget_breach_on_flake_metric(tmp_path: Path) -> None:
    conn = duckdb.connect(str(_budget_desk_lake(tmp_path)), read_only=True)
    try:
        # Window = latest 3 runs (d04-d06); prior window = d01-d03. Flake: 1 of 8 tested nodeids
        # flaky (alpha flaky_two) = 12.5% > 2%. Failure: 4 of 23 decided results failed = 17.39% >
        # 5% (1 skipped excluded). Drift: p95 300 ms vs prior 100 ms = +200% > 20% budget.
        md = reports.run_report("error-budget", conn=conn, params={"runs_window": 3})
        flake = _budget_row(md, "flake_rate")
        assert flake[1] == "12.5" and flake[2] == "2" and flake[3] == "BREACH"
        failure = _budget_row(md, "failure_rate")
        # 4 failed / 23 decided results.
        assert failure[1] == "17.39" and failure[2] == "5" and failure[3] == "BREACH"
        drift = _budget_row(md, "duration_drift")
        assert drift[1] == "200" and drift[2] == "20" and drift[3] == "BREACH"
        # Default window swallows all 4 runs, leaving no prior window.
        default_md = reports.run_report("error-budget", conn=conn)
        default_drift = _budget_row(default_md, "duration_drift")
        assert default_drift[1] == "" and default_drift[3] == "insufficient history"
        assert _budget_row(default_md, "flake_rate")[3] == "BREACH"
    finally:
        conn.close()


def test_desk_debt_ranks_alpha_first(tmp_path: Path) -> None:
    conn = duckdb.connect(str(_budget_desk_lake(tmp_path)), read_only=True)
    try:
        md = reports.run_report("desk-debt", conn=conn)
    finally:
        conn.close()
    rows = [
        _cells(ln)
        for ln in md.splitlines()
        if ln.startswith("|") and not ln.startswith("| desk") and not ln.startswith("| ---")
    ]
    assert [r[0] for r in rows] == ["alpha", "beta", "standalone.py"]
    alpha, beta = rows[0], rows[1]
    # alpha: flaky_one 1 + flaky_two 3 + broken 6 failing results, 2 flaky nodeids.
    assert alpha[1] == "10" and alpha[2] == "2" and alpha[4] == "0"
    assert beta[1] == "0" and beta[2] == "0" and beta[4] == "1"  # one beta skip
    assert float(alpha[3]) == 300.0  # p95 total_ms over the window


def test_error_budget_insufficient_history_thin(tmp_path: Path) -> None:
    path = tmp_path / "thin.duckdb"
    _seed_small_lake(
        path,
        [("t01", 1)],
        [
            (
                "t01",
                "backend/tests/test_alpha_widget.py",
                "backend/tests/test_alpha_widget.py::test_a",
                "passed",
                100.0,
            ),
            (
                "t01",
                "backend/tests/test_beta_clean.py",
                "backend/tests/test_beta_clean.py::test_b",
                "passed",
                100.0,
            ),
        ],
    )
    conn = duckdb.connect(str(path), read_only=True)
    try:
        md = reports.run_report("error-budget", conn=conn)
    finally:
        conn.close()
    assert "insufficient history" in md
    for metric in ("flake_rate", "failure_rate", "duration_drift"):
        cells = _budget_row(md, metric)
        assert cells[1] == ""  # no fake percentages on thin history
        assert cells[3] == "insufficient history"  # never BREACH on thin history


def test_new_reports_are_listed() -> None:
    md = reports.list_reports()
    assert "error-budget" in md and "desk-debt" in md


def test_error_budget_takeaway_names_breaches(tmp_path: Path) -> None:
    """Critique fix: severity belongs in the takeaway line, not only the table."""
    conn = duckdb.connect(str(_budget_desk_lake(tmp_path)), read_only=True)
    try:
        md = reports.run_report("error-budget", conn=conn, params={"runs_window": 3})
    finally:
        conn.close()
    takeaway = next(line for line in md.splitlines() if line.startswith("**Takeaway:**"))
    assert "BREACH" in takeaway and "flake_rate" in takeaway


def test_error_budget_failure_rate_uses_decided_denominator(tmp_path: Path) -> None:
    """D1: unknown outcomes must not dilute the failure rate."""
    path = tmp_path / "decided.duckdb"
    runs = [("d01", 1), ("d02", 2), ("d03", 3)]
    rows = []
    for run_id, _day in runs:
        rows.append((run_id, "test_a.py", "test_a.py::test_broken", "failed", 100.0))
        rows += [(run_id, "test_a.py", f"test_a.py::test_ok{i}", "passed", 10.0) for i in range(16)]
        rows += [
            (run_id, "test_a.py", f"test_a.py::test_unknown{i}", "unknown", 0.0) for i in range(3)
        ]
    _seed_small_lake(path, runs, rows)
    conn = duckdb.connect(str(path), read_only=True)
    try:
        md = reports.run_report("error-budget", conn=conn)
    finally:
        conn.close()
    failure = _budget_row(md, "failure_rate")
    # 3 failed / 51 decided = 5.88% BREACH; all-results dilution would read 5.0%.
    assert failure[1] == "5.88" and failure[3] == "BREACH"
    assert "decided" in failure[4]


def test_desk_debt_splits_curated_topics(tmp_path: Path) -> None:
    """D4: test_curated_<topic> files are distinct desks, not one 'curated'."""
    path = tmp_path / "desks.duckdb"
    runs = [("d01", 1), ("d02", 2), ("d03", 3)]
    rows = []
    for run_id, _day in runs:
        rows.append(
            (
                run_id,
                "backend/tests/test_curated_desk_corpus.py",
                "backend/tests/test_curated_desk_corpus.py::test_x",
                "failed",
                100.0,
            )
        )
        rows.append(
            (
                run_id,
                "backend/tests/test_curated_boxes.py",
                "backend/tests/test_curated_boxes.py::test_y",
                "passed",
                10.0,
            )
        )
        rows += [
            (
                run_id,
                "backend/tests/test_other.py",
                f"backend/tests/test_other.py::test_p{i}",
                "passed",
                5.0,
            )
            for i in range(8)
        ]
    _seed_small_lake(path, runs, rows)
    conn = duckdb.connect(str(path), read_only=True)
    try:
        md = reports.run_report("desk-debt", conn=conn)
    finally:
        conn.close()
    assert "| curated/desk |" in md
    assert "| curated/boxes |" in md
    assert "| curated |" not in md


def _mixed_size_lake(tmp_path: Path) -> Path:
    """One huge run (400) sets the lake max; six normal runs of 100; one tiny
    probe run (2 decided results at 10000 ms). Normal runs are bimodal
    (95x100 ms + 5x10000 ms slow tail) so pooled p95 interpolates across the
    100->10000 gap: a 2-result probe in the window shifts n by 2 and flips
    p95 from 595 to 10000 pre-fix (+1580% manufactured drift)."""
    alpha = "backend/tests/test_alpha_widget.py"
    runs: list[tuple[str, int]] = [("huge", 1)]
    rows: list[tuple[str, str, str, str, float]] = [
        ("huge", "test_huge.py", f"test_huge.py::test_h{i:03d}", "passed", 100.0)
        for i in range(400)
    ]
    normal_ids = [("p01", 2), ("p02", 3), ("p03", 4), ("n01", 5), ("n02", 6), ("n03", 7)]
    runs += normal_ids
    for run_id, _day in normal_ids:
        for i in range(100):
            ms = 10000.0 if i >= 95 else 100.0
            rows.append((run_id, alpha, f"{alpha}::test_n{i:02d}", "passed", ms))
    runs.append(("probe01", 8))
    probe_file = "test_probe_handshake.py"  # desk heuristic -> desk "probe"
    rows.append(("probe01", probe_file, f"{probe_file}::test_handshake_ok", "passed", 10000.0))
    rows.append(("probe01", probe_file, f"{probe_file}::test_handshake_fail", "failed", 10000.0))
    path = tmp_path / "mixed-size.duckdb"
    _seed_small_lake(path, runs, rows)
    return path


def test_error_budget_ignores_tiny_probe_run(tmp_path: Path) -> None:
    conn = duckdb.connect(str(_mixed_size_lake(tmp_path)), read_only=True)
    try:
        md = reports.run_report("error-budget", conn=conn, params={"runs_window": 3})
    finally:
        conn.close()
    drift = _budget_row(md, "duration_drift")
    # Without the probe: current and prior p95 are both 595 ms -> 0% drift.
    assert float(drift[1]) == 0.0 and drift[3] == "within budget"
    assert "595" in drift[4]


def test_desk_debt_excludes_tiny_probe_run(tmp_path: Path) -> None:
    conn = duckdb.connect(str(_mixed_size_lake(tmp_path)), read_only=True)
    try:
        md = reports.run_report("desk-debt", conn=conn)
    finally:
        conn.close()
    assert "| probe |" not in md  # the probe's failure is not window debt
    alpha = _cells(next(ln for ln in md.splitlines() if ln.startswith("| alpha |")))
    assert alpha[1] == "0" and alpha[5] == "600"  # 6 normal runs x 100, probe excluded


def _pre_total_us_lake(path: Path) -> Path:
    """A lake written before the additive total_us/skip_reason/name_fingerprint
    columns existed. The hand DDL is intentional and must stay literal: the
    fixture's whole point is the old shape, so lake.ensure_schema (which
    would erase the defect) is never run on it — the one sanctioned
    exception to the seedutil rule (see seedutil's docstring)."""
    conn = duckdb.connect(str(path))
    try:
        conn.execute(
            "CREATE TABLE runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP,"
            " finished_at TIMESTAMP, stage VARCHAR, exit_code INTEGER, verdict VARCHAR,"
            " passed INTEGER, failed INTEGER, skipped INTEGER, xfail INTEGER, host VARCHAR)"
        )
        conn.execute(
            "CREATE TABLE test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
            " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR,"
            " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT,"
            " attempt INTEGER, PRIMARY KEY (run_id, nodeid))"
        )
        conn.execute(
            "INSERT INTO runs VALUES ('r1', '2026-01-01T09:00:00',"
            " '2026-01-01T09:05:00', 'suite', 0, 'trustworthy', 2, 0, 0, 0, 'mac')"
        )
        conn.executemany(
            "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code,"
            " signature, setup_ms, call_ms, teardown_ms, total_ms, attempt)"
            " VALUES ('r1', ?, ?, 1, 'passed', 'ok', NULL, 1, 8, 1, ?, 1)",
            [
                ("test_old.py::test_ancient_slow", "test_old.py", 9000),
                ("test_old.py::test_ancient_fast", "test_old.py", 10),
            ],
        )
    finally:
        conn.close()
    return path


def test_pre_column_lake_degrades_until_writable_connect(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Doctrine: reports never migrate on read. A pre-column lake renders
    the schema-behind markdown naming the binder error and migration, and
    is left untouched; after a writable ``lake.connect()`` (the ingest
    path, which runs ``ensure_schema``) the same report renders rows.
    Stale local lakes are reset, not upgraded by reads."""
    lake_mod = pytest.importorskip(f"{_pkg.__name__}.lake")
    monkeypatch.setitem(sys.modules, LAKE_KEY, lake_mod)
    monkeypatch.setattr(_pkg, "lake", lake_mod, raising=False)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "home" / "runs"))
    path = Path(lake_mod.lake_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    _pre_total_us_lake(path)

    md = reports.run_report("slow")
    assert "test_old.py::test_ancient_slow" not in md
    assert "schema is behind" in md and "no lake file" not in md
    assert "Binder" in md and "total_us" in md and "visibility-ingest" in md
    conn = duckdb.connect(str(path), read_only=True)
    try:
        columns = {row[0] for row in conn.execute("DESCRIBE test_results").fetchall()}
    finally:
        conn.close()
    assert "total_us" not in columns  # the read left the lake untouched

    # A writable connect runs ensure_schema itself (ingest simulation).
    writable = lake_mod.connect(read_only=False)
    writable.close()
    md = reports.run_report("slow")
    assert "test_old.py::test_ancient_slow" in md
    assert "no lake data yet" not in md
    conn = duckdb.connect(str(path), read_only=True)
    try:
        columns = {row[0] for row in conn.execute("DESCRIBE test_results").fetchall()}
    finally:
        conn.close()
    assert {"total_us", "skip_reason", "name_fingerprint"} <= columns


# --- spec mechanism: a catalogue row, a per-report empty state, one doctrine ---


def test_every_description_is_a_catalogue_row() -> None:
    """`report --list` is an index, not an essay: one scannable line per row.

    The reading guide (thresholds, heuristics, what a column means) belongs in the spec module's
    docstring; the description is what a reader skims in the catalogue and sees above the table.
    """
    over = {
        name: len(spec.description)
        for name, spec in reports.REPORTS.items()
        if len(spec.description) > 200
    }
    assert over == {}, "description over the catalogue bound (200 chars)"


def test_empty_state_is_one_short_line_per_report() -> None:
    """A report's absence line is data in `_catalogue.py`, beside the report's name.

    Before this, five reports could only explain an empty page in a
    1,400-character description: the renderer's note table was private.
    """
    notes = reports.EMPTY_NOTES
    assert {
        "risk-heatmap",
        "route-risk",
        "blind-spots",
        "surface-usage",
        "release-ledger",
        "defect-density",
    } <= set(notes)
    for name, note in notes.items():
        assert name in reports.REPORTS, f"{name}: an absence line for no report is dead data"
        assert note == note.strip() and "\n" not in note, f"{name}: one line"
        assert len(note) <= 160, f"{name}: an empty note is one short line, not a paragraph"


def test_rendering_an_empty_page_uses_that_reports_note(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Change the data alone and the empty page changes: the note is the report's."""
    note = reports.EMPTY_NOTES["blind-spots"]
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        before = reports.run_report("blind-spots", conn=conn)
        monkeypatch.setitem(reports.EMPTY_NOTES, "blind-spots", "DOCTORED absence line")
        after = reports.run_report("blind-spots", conn=conn)
    finally:
        conn.close()
    assert note in before, "the production note renders on an empty page"
    assert "DOCTORED absence line" in after
    assert note not in after


def test_default_limit_is_per_report_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """desk-debt shows 200 rows because its `_catalogue.py` entry says so, not a table."""
    path = tmp_path / "desks.duckdb"
    conn = seed_conn(path)
    try:
        for day, desk in enumerate(("alpha", "beta", "gamma"), start=1):
            run_id = f"r{day}"
            insert_run(conn, run_id=run_id, started_at=f"2026-03-{day:02d}T09:00:00", stage="suite")
            insert_result(conn, run_id=run_id, nodeid=f"test_{desk}_x.py::t", outcome="failed")
    finally:
        conn.close()
    assert reports.DEFAULT_LIMITS["desk-debt"] == 200, "the depth is written down"

    def desks() -> list[str]:
        checks = duckdb.connect(str(path), read_only=True)
        try:
            md = reports.run_report("desk-debt", conn=checks)
        finally:
            checks.close()
        return [
            _cells(line)[0]
            for line in md.splitlines()
            if line.startswith("|") and not line.startswith(("| desk", "| ---"))
        ]

    assert desks() == ["alpha", "beta", "gamma"]
    monkeypatch.setitem(reports.DEFAULT_LIMITS, "desk-debt", 1)
    assert len(desks()) == 1


def test_shared_doctrine_has_one_definition() -> None:
    """A copy of the completeness floor or the pair expansion in a spec is drift.

    Both were copy-pasted before `reports_sql/_shared.py` existed; the next
    edit to the rule would have missed a copy and silently changed one report's
    question. The fragments live in one module and the specs interpolate them.
    """
    from tdt_test_visibility import reports_sql

    pkg = Path(reports_sql.__file__).parent
    sources = {path.name: path.read_text(encoding="utf-8") for path in pkg.glob("*.py")}
    for marker in ("0.25 * m.max_n", "range(1, len(line_ranges), 2)"):
        holders = sorted(name for name, text in sources.items() if marker in text)
        assert holders == ["_shared.py"], f"{marker} is defined outside _shared.py"
    for name in ("error-budget", "desk-debt", "release-ledger", "defect-density"):
        assert "complete_runs AS" in reports.REPORTS[name].sql_template, name
    for name in ("route-risk", "risk-heatmap"):
        assert "pairs AS (" in reports.REPORTS[name].sql_template, name
