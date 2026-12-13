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
