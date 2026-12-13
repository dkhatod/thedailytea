"""Consumer tests for the visibility CLI registry and default lake ingest.

Drives the public `observe` surface plus the in-process registry: a new
subcommand must be one COMMANDS entry, and every observed run must land in
the lake by default (no explicit `observe ingest` needed).
"""

from __future__ import annotations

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

    for name in ("run", "show", "report", "sql", "ingest"):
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
    assert done.returncode == 0  # graceful markdown, never an exception
    assert "rejected" in (done.stdout + done.stderr).lower()


def test_agent_routes_dispatch_generically_from_registry(tmp_path: Path) -> None:
    """observe <route> needs no COMMANDS entry: agentloop.ROUTES is the registry."""
    done = subprocess.run(
        [str(PY), str(OBSERVE), "quarantine"],
        capture_output=True,
        text=True,
        env=_env(tmp_path),
        cwd=ROOT,
        timeout=60,
    )
    assert done.returncode == 0
    assert "quarantine" in done.stdout.lower()


def _seed_strict_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, flaky: bool
) -> None:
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
        **{
            f"test_strict.py::test_stable_{i}": ["passed"] * 3 for i in range(9)
        },
    }
    conn = connect()
    try:
        for day in (1, 2, 3):
            run_id = f"s{day:02d}"
            outcomes = [seq[day - 1] for seq in sequences.values()]
            failed = outcomes.count("failed")
            conn.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    f"2026-02-{day:02d}T09:00:00",
                    f"2026-02-{day:02d}T09:05:00",
                    "suite",
                    1 if failed else 0,
                    "trustworthy",
                    len(outcomes) - failed,
                    failed,
                    0,
                    0,
                    "mac",
                ),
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
        "| metric | evidence | verdict |\n| --- | --- | --- |\n"
        "| flake_rate | a\\|b | BREACH |\n"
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
