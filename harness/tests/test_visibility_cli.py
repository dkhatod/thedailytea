"""Consumer tests for the visibility CLI registry and default lake ingest.

Drives the public `observe` surface plus the in-process registry: a new
subcommand must be one COMMANDS entry, and every observed run must land in
the lake by default (no explicit `observe ingest` needed).
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
PY = Path(sys.executable)

sys.path.insert(0, str(TOOL_DIR))

# Shared lake seeding, loaded by path: pytest's importlib mode never puts
# this directory on sys.path (see test_schemathesis_app.py).
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_run = _seedutil.insert_run

SUITE = {
    "test_sample.py": """
def test_pass():
    assert True

def test_fail():
    assert 1 == 2, "one is not two"
"""
}


def _env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(tmp_path / "vis")
    return env


def _write_suite(tmp_path: Path) -> Path:
    suite_dir = tmp_path / "suite"
    suite_dir.mkdir()
    for name, body in SUITE.items():
        (suite_dir / name).write_text(body, encoding="utf-8")
    return suite_dir / "test_sample.py"


def test_command_registry_exposes_every_subcommand() -> None:
    from tdt_test_visibility import cli

    for name in ("run", "show", "report", "sql", "ingest", "affected"):
        assert callable(cli.COMMANDS[name]), f"missing subcommand: {name}"
    assert cli.main(["bogus-command"]) == 2


def test_observed_run_lands_in_lake_without_explicit_ingest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    target = _write_suite(tmp_path)
    done = subprocess.run(
        [
            str(PY),
            str(OBSERVE),
            "run",
            "cli-auto-ingest",
            "--",
            str(PY),
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:randomly",
            str(target),
        ],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        cwd=ROOT,
        timeout=120,
    )
    assert done.returncode != 0  # the synthetic failure is observed faithfully

    # No `observe ingest` was run: the lake must already hold the run.
    from tdt_test_visibility.lake import connect

    conn = connect(read_only=True)
    try:
        rows = conn.execute(
            "SELECT stage, passed, failed FROM runs WHERE stage = 'cli-auto-ingest'"
        ).fetchall()
        signatures = conn.execute(
            "SELECT signature FROM test_results WHERE outcome = 'failed'"
        ).fetchall()
    finally:
        conn.close()
    assert rows == [("cli-auto-ingest", 1, 1)]
    assert signatures and signatures[0][0]  # failure excerpt normalized to a signature


def test_auto_ingest_failure_never_changes_run_exit_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility import cli, lake

    def _boom() -> list[str]:
        raise RuntimeError("lake unavailable")

    monkeypatch.setattr(lake, "ingest_all_pending", _boom)
    passing = tmp_path / "test_passing.py"
    passing.write_text("def test_pass():\n    assert True\n", encoding="utf-8")
    rc = cli.run_command(
        ["cli-fallback", "--", str(PY), "-m", "pytest", "-q", "-p", "no:randomly", str(passing)]
    )
    assert rc == 0


def test_sql_command_rejects_mutation(tmp_path: Path) -> None:
    done = subprocess.run(
        [str(PY), str(OBSERVE), "sql", "DELETE FROM runs"],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        cwd=ROOT,
        timeout=60,
    )
    # Graceful markdown, never an exception -- and never exit 0. This assertion used to demand 0,
    # which made a rejected query indistinguishable from a successful one to any `|| fail` chain;
    # the red team caught it on 13 Dec. Rendering is what "graceful" means, not success.
    assert done.returncode == 2
    assert "Traceback" not in (done.stdout + done.stderr)
    assert "rejected" in (done.stdout + done.stderr).lower()


def _seed_strict_lake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, flaky: bool) -> None:
    """Seed 3 complete runs in a tmp lake via ``lake.connect`` (mirrors the
    ``_seed_small_lake`` inserts in test_visibility_reports.py).

    10 nodeids per run; the candidate nodeid passes, fails, passes when
    ``flaky`` (1 flaky / 10 tested = 10% > 2% budget) and always passes
    otherwise. Duration drift stays 'insufficient history' (no prior
    window), isolating the flake_rate verdict.
    """
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility.lake import connect

    candidate = "test_strict.py::test_candidate"
    sequences: dict[str, list[str]] = {
        candidate: ["passed", "failed", "passed"] if flaky else ["passed"] * 3,
        **{f"test_strict.py::test_stable_{i}": ["passed"] * 3 for i in range(9)},
    }
    conn = connect()
    try:
        for day in (1, 2, 3):
            run_id = f"s{day:02d}"
            outcomes = [seq[day - 1] for seq in sequences.values()]
            failed = outcomes.count("failed")
            insert_run(
                conn,
                run_id=run_id,
                started_at=f"2026-02-{day:02d}T09:00:00",
                finished_at=f"2026-02-{day:02d}T09:05:00",
                stage="suite",
                exit_code=1 if failed else 0,
                verdict="trustworthy",
                passed=len(outcomes) - failed,
                failed=failed,
                skipped=0,
                xfail=0,
                host="mac",
            )
            for nodeid, seq in sequences.items():
                outcome = seq[day - 1]
                conn.execute(
                    "INSERT INTO test_results (run_id, nodeid, file, line, outcome,"
                    " reason_code, signature, setup_ms, call_ms, teardown_ms, total_ms,"
                    " attempt) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        run_id,
                        nodeid,
                        "test_strict.py",
                        1,
                        outcome,
                        "ok" if outcome == "passed" else "assertion",
                        None,
                        10,
                        80,
                        10,
                        100,
                        1,
                    ),
                )
    finally:
        conn.close()


def _observe_report(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PY), str(OBSERVE), "report", *args],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        cwd=ROOT,
        timeout=60,
    )


def test_strict_report_exits_1_on_breach_but_still_renders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_strict_lake(tmp_path, monkeypatch, flaky=True)
    done = _observe_report(tmp_path, "error-budget", "--strict", "--runs-window", "3")
    assert done.returncode == 1
    # Rendering is exactly as today: the table is still printed.
    assert "| flake_rate |" in done.stdout
    assert "| BREACH |" in done.stdout
    plain = _observe_report(tmp_path, "error-budget", "--runs-window", "3")
    assert plain.returncode == 0
    assert plain.stdout == done.stdout


def test_strict_report_exits_0_within_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_strict_lake(tmp_path, monkeypatch, flaky=False)
    # --strict before the name and --limit after it: flags compose in any order.
    done = _observe_report(tmp_path, "--strict", "error-budget", "--limit", "10")
    assert done.returncode == 0
    assert "| within budget |" in done.stdout
    # 'insufficient history' verdicts (duration drift has no prior window)
    # must never fail strict.
    assert "insufficient history" in done.stdout


def test_strict_on_slow_report_is_noop_exit_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Only error-budget emits BREACH today; slow has no verdict column, so
    # strict is a no-op even on a lake whose error-budget would breach.
    _seed_strict_lake(tmp_path, monkeypatch, flaky=True)
    done = _observe_report(tmp_path, "slow", "--strict", "--threshold-ms", "10")
    assert done.returncode == 0
    assert "| nodeid |" in done.stdout  # table rendered, no verdict column


def test_strict_unknown_report_is_usage_error(tmp_path: Path) -> None:
    done = _observe_report(tmp_path, "no-such-report", "--strict")
    assert done.returncode == 2


def test_has_breach_is_header_aware_not_substring() -> None:
    from tdt_test_visibility import reports

    header = "| metric | observed_pct | budget_pct | verdict | evidence |"
    sep = "| --- | --- | --- | --- | --- |"
    # Exact BREACH in the verdict column -> breach.
    breach = f"{header}\n{sep}\n| flake_rate | 10 | 2 | BREACH | 1 flaky |\n"
    assert reports.has_breach(breach) is True
    # BREACH in the takeaway prose or a non-verdict cell is not a verdict.
    prose = "**Takeaway:** BUDGET BREACH: flake_rate.\n" + (
        f"{header}\n{sep}\n| flake_rate | 0 | 2 | within budget | BREACH |\n"
    )
    assert reports.has_breach(prose) is False
    # Not exactly BREACH -> no breach (no substring luck).
    near = f"{header}\n{sep}\n| flake_rate | 0 | 2 | BREACHING | x |\n"
    assert reports.has_breach(near) is False
    # Insufficient history never fails strict.
    thin = f"{header}\n{sep}\n| flake_rate |  | 2 | insufficient history | x |\n"
    assert reports.has_breach(thin) is False
    # No verdict column -> no breach, whatever other cells say.
    no_verdict = "| nodeid | p95_ms |\n| --- | --- |\n| test_x | BREACH |\n"
    assert reports.has_breach(no_verdict) is False
    # An escaped pipe in an earlier cell must not shift the verdict column.
    escaped = (
        "| metric | evidence | verdict |\n| --- | --- | --- |\n| flake_rate | a\\|b | BREACH |\n"
    )
    assert reports.has_breach(escaped) is True
    # A data cell that merely says 'verdict' is not a header row and must
    # not move the verdict column for later rows.
    data_verdict = (
        f"{header}\n{sep}\n"
        "| flake_rate | 0 | 2 | within budget | verdict |\n"
        "| failure_rate | 9 | 5 | BREACH | x |\n"
    )
    assert reports.has_breach(data_verdict) is True


def _seed_drift_only_lake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Seed 6 passed-only runs via the lake API (mirrors ``_seed_strict_lake``).

    Prior window (days 1-3) at 100 ms, current window (days 4-6) at 300 ms:
    with ``--runs-window 3`` only duration_drift breaches (+200% > 20%);
    flake_rate and failure_rate stay within budget. This is the graduation
    lake: unscoped strict fails on drift alone, scoped strict on the two
    mature metrics must not.
    """
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility.lake import connect

    nodeids = [
        "test_strict.py::test_candidate",
        *[f"test_strict.py::test_stable_{i}" for i in range(9)],
    ]
    conn = connect()
    try:
        for day in range(1, 7):
            run_id = f"s{day:02d}"
            total_ms = 100 if day <= 3 else 300
            insert_run(
                conn,
                run_id=run_id,
                started_at=f"2026-02-{day:02d}T09:00:00",
                finished_at=f"2026-02-{day:02d}T09:05:00",
                stage="suite",
                exit_code=0,
                verdict="trustworthy",
                passed=len(nodeids),
                failed=0,
                skipped=0,
                xfail=0,
                host="mac",
            )
            for nodeid in nodeids:
                conn.execute(
                    "INSERT INTO test_results (run_id, nodeid, file, line, outcome,"
                    " reason_code, signature, setup_ms, call_ms, teardown_ms, total_ms,"
                    " attempt) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        run_id,
                        nodeid,
                        "test_strict.py",
                        1,
                        "passed",
                        "ok",
                        None,
                        10,
                        total_ms - 20,
                        10,
                        total_ms,
                        1,
                    ),
                )
    finally:
        conn.close()


def test_has_breach_scoped_to_first_column_metric() -> None:
    from tdt_test_visibility import reports

    header = "| metric | observed_pct | budget_pct | verdict | evidence |"
    sep = "| --- | --- | --- | --- | --- |"
    md = (
        f"{header}\n{sep}\n"
        "| flake_rate | 10 | 2 | BREACH | 1 flaky |\n"
        "| failure_rate | 0 | 5 | within budget | BREACH |\n"
        "| duration_drift | 200 | 20 | BREACH | p95 |\n"
    )
    # Unscoped (today's semantics) still sees any BREACH.
    assert reports.has_breach(md) is True
    # Scoped: only rows whose first (metric) cell is in the set count.
    assert reports.has_breach(md, metrics={"flake_rate"}) is True
    assert reports.has_breach(md, metrics=["duration_drift"]) is True
    assert reports.has_breach(md, metrics={"failure_rate"}) is False
    assert reports.has_breach(md, metrics=set()) is False
    assert reports.has_breach(md, metrics={"no_such_metric"}) is False
    # Exact cell match, no prefix luck: flake_rate_extra is not flake_rate.
    prefixed = f"{header}\n{sep}\n| flake_rate_extra | 9 | 2 | BREACH | x |\n"
    assert reports.has_breach(prefixed) is True
    assert reports.has_breach(prefixed, metrics={"flake_rate"}) is False
    # Scoped verdicts still respect the verdict column, not prose/evidence.
    assert reports.has_breach(md, metrics={"failure_rate"}) is False


def test_strict_metric_scoped_to_flake_rate_breaches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_strict_lake(tmp_path, monkeypatch, flaky=True)
    # Flag before the name, value consumed as a value (not a second name),
    # and --runs-window composes after it.
    done = _observe_report(
        tmp_path,
        "--strict-metric",
        "flake_rate",
        "error-budget",
        "--runs-window",
        "3",
    )
    assert done.returncode == 1
    assert "| flake_rate |" in done.stdout
    assert "| BREACH |" in done.stdout
    # Same lake scoped to a within-budget metric exits 0 (failure_rate is
    # 1/30 = 3.33% < 5% here), composing with other params in any order.
    other = _observe_report(
        tmp_path,
        "error-budget",
        "--strict-metric",
        "failure_rate",
        "--threshold-ms",
        "10",
        "--limit",
        "10",
        "--runs-window",
        "3",
    )
    assert other.returncode == 0
    assert other.stdout == done.stdout


def test_strict_metric_graduation_drift_only_breach_is_scoped_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_drift_only_lake(tmp_path, monkeypatch)
    # Graduation use-case: only duration_drift breaches, so scoped strict
    # on the mature metrics passes while the report still renders the drift
    # BREACH row.
    scoped_out = _observe_report(
        tmp_path,
        "error-budget",
        "--strict-metric",
        "flake_rate,failure_rate",
        "--runs-window",
        "3",
    )
    assert scoped_out.returncode == 0
    assert "| duration_drift |" in scoped_out.stdout
    assert "| BREACH |" in scoped_out.stdout
    assert "| flake_rate | 0 |" in scoped_out.stdout
    # Unscoped --strict on the identical lake/render exits 1.
    unscoped = _observe_report(tmp_path, "error-budget", "--strict", "--runs-window", "3")
    assert unscoped.returncode == 1
    assert unscoped.stdout == scoped_out.stdout
    # Scoping to the breaching metric (csv spaces tolerated) exits 1.
    scoped_in = _observe_report(
        tmp_path,
        "error-budget",
        "--strict-metric",
        "flake_rate, duration_drift",
        "--runs-window",
        "3",
    )
    assert scoped_in.returncode == 1


def test_strict_metric_wins_over_strict_when_both_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Precedence pin: when both flags are present the metric list wins, so
    # a scoped-out drift BREACH exits 0 despite --strict; scoping to the
    # breaching metric still exits 1. Order of the flags does not matter.
    _seed_drift_only_lake(tmp_path, monkeypatch)
    scoped_out = _observe_report(
        tmp_path,
        "--strict",
        "error-budget",
        "--strict-metric",
        "flake_rate,failure_rate",
        "--runs-window",
        "3",
    )
    assert scoped_out.returncode == 0
    scoped_in = _observe_report(
        tmp_path,
        "error-budget",
        "--strict-metric",
        "duration_drift",
        "--strict",
        "--runs-window",
        "3",
    )
    assert scoped_in.returncode == 1


def test_strict_metric_unknown_is_rc2_but_still_renders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_strict_lake(tmp_path, monkeypatch, flaky=True)
    done = _observe_report(
        tmp_path,
        "error-budget",
        "--strict-metric",
        "bogus_metric,flake_rate",
        "--runs-window",
        "3",
    )
    assert done.returncode == 2
    # Render first, then exit (mirrors --strict): the table is still printed.
    assert "| flake_rate |" in done.stdout
    assert "bogus_metric" in done.stderr
    for valid in ("flake_rate", "failure_rate", "duration_drift"):
        assert valid in done.stderr


def test_strict_metric_missing_value_is_rc2_but_still_renders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_strict_lake(tmp_path, monkeypatch, flaky=True)
    done = _observe_report(tmp_path, "error-budget", "--strict-metric")
    assert done.returncode == 2
    assert "| flake_rate |" in done.stdout
    assert "--strict-metric" in done.stderr


def test_strict_metric_on_non_error_budget_is_rc2_but_still_renders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Scoped strict is error-budget only (the only metric-bearing report);
    # other reports render, then exit 2 with that message.
    _seed_strict_lake(tmp_path, monkeypatch, flaky=True)
    done = _observe_report(
        tmp_path, "slow", "--strict-metric", "flake_rate", "--threshold-ms", "10"
    )
    assert done.returncode == 2
    assert "| nodeid |" in done.stdout
    assert "error-budget" in done.stderr
    assert "--strict-metric" in done.stderr


def test_strict_metric_unknown_report_is_rc2(tmp_path: Path) -> None:
    done = _observe_report(tmp_path, "no-such-report", "--strict-metric", "flake_rate")
    assert done.returncode == 2


def test_strict_metric_insufficient_history_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_strict_lake(tmp_path, monkeypatch, flaky=False)
    # duration_drift has no prior window in a 3-run lake: insufficient
    # history must never fail scoped strict.
    done = _observe_report(
        tmp_path,
        "error-budget",
        "--strict-metric",
        "duration_drift",
        "--runs-window",
        "3",
    )
    assert done.returncode == 0
    assert "insufficient history" in done.stdout


# --- Report/route usage telemetry (the report_usage lake table) ------------
# Best-effort and additive: an executed report / sql / affected / agent-loop
# route leaves one row so unused surfaces can be pruned quarterly. Recording
# trouble must never change a command's exit code or output, and a missing
# lake is skipped silently (read-only commands must not create one just to
# record that they ran).


def _seed_empty_lake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility.lake import connect

    conn = connect()
    conn.close()


def _usage_rows() -> list[tuple[str, str, str]]:
    from tdt_test_visibility.lake import connect

    conn = connect(read_only=True)
    try:
        rows = conn.execute(
            "SELECT surface, name, via, invoked_at IS NOT NULL FROM report_usage"
            " ORDER BY surface, name"
        ).fetchall()
    finally:
        conn.close()
    assert all(row[3] for row in rows)
    return [(row[0], row[1], row[2]) for row in rows]


def test_dispatch_records_report_sql_affected_and_route_usage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)
    from tdt_test_visibility import cli

    assert cli.main(["report", "slow"]) == 0
    assert cli.main(["sql", "SELECT 1"]) == 0
    assert cli.main(["affected", "--base", "HEAD"]) == 0
    assert cli.main(["digest"]) == 0
    # A second route: the recorded name is the route, not a shared bucket.
    assert cli.main(["quarantine"]) == 0
    # Only an executed report counts: an unknown name is a usage error.
    assert cli.main(["report", "no-such-report"]) == 2
    assert _usage_rows() == [
        ("affected", "affected", "cli"),
        ("report", "slow", "cli"),
        ("route", "digest", "cli"),
        ("route", "quarantine", "cli"),
        ("sql", "sql", "cli"),
    ]


def test_usage_recording_skips_missing_lake_without_creating_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "vis"))
    from tdt_test_visibility import cli, lake

    # Subject: the recorder must not create a lake to file telemetry in. The
    # codes are the commands' own (§1.3): report 0 for a human, `sql` 2.
    assert cli.main(["report", "slow"]) == 0
    assert cli.main(["sql", "SELECT 1"]) == 2
    assert not lake.lake_path().is_file()


def test_usage_recording_failure_never_changes_exit_code(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)
    from tdt_test_visibility import cli, lake

    real_connect = lake.connect
    # Baseline exit codes on a healthy lake: what follows must match them.
    assert cli.main(["report", "slow"]) == 0
    assert cli.main(["sql", "SELECT 1"]) == 0
    capsys.readouterr()

    def _boom_connect(*args: object, **kwargs: object) -> None:
        raise RuntimeError("lake locked")

    monkeypatch.setattr(lake, "connect", _boom_connect)
    # Locked/corrupt lake: both still render; the code is the command's own,
    # not the recorder's — report 0, `sql` 2 because nothing was measured. The
    # stream is clean too, so a swallowed error cannot leak as noise.
    assert cli.main(["report", "slow"]) == 0
    assert cli.main(["sql", "SELECT 1"]) == 2
    broken = capsys.readouterr()
    assert broken.err == ""
    assert "locked" not in broken.out
    monkeypatch.setattr(lake, "connect", real_connect)

    def _boom_record(*args: object, **kwargs: object) -> None:
        raise RuntimeError("record failed")

    # A route handler owns its own connect (a broken lake is its rc 2,
    # pre-existing), so isolate the recorder here: the codes are the
    # healthy-lake baselines above, which is this test's subject.
    monkeypatch.setattr(lake, "record_report_usage", _boom_record)
    assert cli.main(["digest"]) == 0
    assert "Failure digest" in capsys.readouterr().out
    assert cli.main(["report", "slow"]) == 0
    assert cli.main(["sql", "SELECT 1"]) == 0


def test_usage_recording_is_invisible_on_stdout_and_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Telemetry must not be reader-visible.

    Treatment: the command records a row (asserted, so the arm really ran).
    Control: the same command with the recording pass turned off at the
    dispatch seam. Telemetry is invisible iff both arms print the same bytes.
    """
    _seed_empty_lake(tmp_path, monkeypatch)
    from tdt_test_visibility import cli

    assert cli.main(["digest"]) == 0
    recorded = capsys.readouterr()
    assert _usage_rows() == [("route", "digest", "cli")]

    monkeypatch.setattr(cli, "_record_usage", lambda *args, **kwargs: None)
    assert cli.main(["digest"]) == 0
    control = capsys.readouterr()

    assert recorded.out == control.out
    assert recorded.err == control.err == ""


def test_a_sql_error_exits_two_so_a_chain_cannot_read_it_as_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The body said "# SQL error" and the exit code said 0 (red team, 13 Dec)."""
    from tdt_test_visibility.cli import _sql_command

    # Pin the arm the name promises — a lake that exists and cannot answer.
    # The default home made this pass or fail by machine state (red at a clean
    # worktree's head: it got the "no lake data yet" page instead).
    _seed_empty_lake(tmp_path, monkeypatch)
    assert _sql_command(["select * from no_such_table"]) == 2
    assert "SQL error" in capsys.readouterr().out
