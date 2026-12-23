"""Honest exits: nothing measured, a dirty tree, and the lake it read.

Red team, 13 Dec, four ways this tooling misled a reader -- and the owner's
route audit, which found five routes exiting 0 with nothing measured:

- `--strict` on an empty lake exits 0 for every report: with no data there is
  no breach, so the strictest mode was the only guaranteed pass.
- `observe affected --base HEAD` answers for the committed tree while the tree
  is dirty, byte-identical to "nothing changed" and with no warning.
- the tool never named the lake it read, and `VISIBILITY_HOME` names the
  *runs* directory (the lake is its sibling), so a wrong home reads a
  different file one level up without a word.
- five bare routes exited 0 with nothing measured.

Every falsifier below fails on the tree that shipped those behaviours.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"
OBSERVE = TOOL_DIR / "observe"
PY = Path(sys.executable)

sys.path.insert(0, str(ROOT))

_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_run = _seedutil.insert_run


def _env(tmp_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["VISIBILITY_HOME"] = str(tmp_path / "vis")
    return env


def _seed_empty_lake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A lake that exists and holds nothing: measured, and found empty."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    from tools.test_visibility.lake import connect

    connect().close()


# The four lies, each with the falsifier that fails on the tree that shipped it.
#
# Red team, 13 Dec: `--strict` on an empty lake exits 0 for every report, so the
# strictest mode was the only guaranteed pass; `affected` answered for a clean
# tree while the tree was dirty; the tool never named the lake it read. Each
# falsifier below fails on the tree that shipped those behaviours.

_READ_ROUTES = ("digest", "brief", "quarantine", "run-health")


def _run_cli(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    home: Path,
    *args: str,
) -> tuple[int, str, str]:
    """Run one `observe` command in-process: (rc, stdout, stderr)."""
    from tools.test_visibility import cli

    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    rc = cli.main(list(args))
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _lake_file(home: Path) -> Path:
    """The lake for a VISIBILITY_HOME: it names the *runs* dir; the lake is its sibling."""
    return home.parent / "visibility.duckdb"


def _source_line(out: str) -> str:
    return next(line for line in out.splitlines() if line.startswith("_Source:"))


@pytest.mark.parametrize("report", ["slow", "error-budget"])
def test_strict_exits_2_when_there_is_nothing_to_be_strict_about(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], report: str
) -> None:
    # No lake file at all: `--strict` used to print "no lake data yet" and exit 0.
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "no-lake", "report", report, "--strict")
    assert rc == 2
    assert "**Takeaway:**" in out  # renders first: the reader sees why, then the rc
    assert "nothing measured" in err
    assert str(_lake_file(tmp_path / "no-lake")) in err
    # Non-strict stays a reading, not a gate.
    rc_plain, _, err_plain = _run_cli(capsys, monkeypatch, tmp_path / "no-lake", "report", report)
    assert (rc_plain, err_plain) == (0, "")


def test_strict_exits_2_on_a_lake_that_holds_no_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)  # lake file exists, zero runs
    rc, out, err = _run_cli(
        capsys, monkeypatch, tmp_path / "vis", "report", "error-budget", "--strict"
    )
    assert rc == 2
    assert "| insufficient history |" in out  # every metric row is still rendered
    assert "nothing measured" in err and "runs=0" in err


def test_strict_exits_2_when_the_report_matched_no_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)
    from tools.test_visibility.lake import connect

    conn = connect()
    try:
        insert_run(conn, run_id="r1", started_at="2026-02-01T09:00:00")
    finally:
        conn.close()
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "vis", "report", "slow", "--strict")
    assert rc == 2
    assert "rows=0" in err
    assert "**Takeaway:** 0 rows matched." in out


def test_strict_metric_is_gated_by_the_same_nothing_measured_rule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)
    rc, _, err = _run_cli(
        capsys,
        monkeypatch,
        tmp_path / "vis",
        "report",
        "error-budget",
        "--strict-metric",
        "flake_rate",
    )
    assert rc == 2
    assert "nothing measured" in err


def _git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "backend" / "app").mkdir(parents=True)
    (repo / "backend" / "app" / "config.py").write_text("A = 1\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["backend/", ""]\nscan_roots = ["backend"]\n\n'
        "[tool.tdt.seam_checks]\n",
        encoding="utf-8",
    )
    for command in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        ["git", "-c", "user.email=t@example.test", "-c", "user.name=t", "commit", "-qm", "base"],
    ):
        subprocess.run(command, cwd=repo, check=True, capture_output=True, timeout=60)
    return repo


def test_affected_warns_that_a_dirty_tree_is_not_what_it_answered_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _git_repo(tmp_path)
    _seed_empty_lake(tmp_path, monkeypatch)
    monkeypatch.chdir(repo)
    clean = _run_cli(capsys, monkeypatch, tmp_path / "vis", "affected", "--base", "HEAD", "--json")
    (repo / "backend" / "app" / "config.py").write_text("A = 2\n", encoding="utf-8")
    dirty = _run_cli(capsys, monkeypatch, tmp_path / "vis", "affected", "--base", "HEAD", "--json")

    assert clean[0] == dirty[0] == 0
    assert json.loads(dirty[1])["changed_files"] == []  # the diff really is empty
    assert clean[1] == dirty[1]  # CI computes the same selection; only honesty is added
    assert clean[2] == ""
    assert "1 uncommitted change" in dirty[2]
    assert "commit" in dirty[2] and "--base" in dirty[2]


def test_affected_names_the_lake_it_selected_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _git_repo(tmp_path)
    _seed_empty_lake(tmp_path, monkeypatch)
    monkeypatch.chdir(repo)
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "vis", "affected", "--base", "HEAD")
    assert rc == 0
    assert str(_lake_file(tmp_path / "vis")) in _source_line(err)
    # stdout stays pipeable nodeids; the honesty goes to stderr.
    assert not [line for line in out.splitlines() if line.startswith("_Source:")]

    rc_json, out_json, _ = _run_cli(
        capsys, monkeypatch, tmp_path / "vis", "affected", "--base", "HEAD", "--json"
    )
    assert rc_json == 0
    assert json.loads(out_json)["lake"] == str(_lake_file(tmp_path / "vis"))


@pytest.mark.parametrize("route", _READ_ROUTES)
def test_a_read_route_without_a_lake_exits_2_and_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], route: str
) -> None:
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "no-lake", route)
    assert rc == 2
    assert out == ""  # no fabricated "none recorded" body
    assert str(_lake_file(tmp_path / "no-lake")) in err
    assert "observe run" in err  # what to run to collect one


@pytest.mark.parametrize("route", _READ_ROUTES)
def test_a_read_route_on_an_empty_lake_says_so_and_names_the_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], route: str
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "vis", route)
    assert rc == 0
    assert "nothing to report: 0 rows from" in out
    assert str(_lake_file(tmp_path / "vis")) in out
    assert "runs=0" in _source_line(out)
    assert err == ""


def test_sql_without_a_lake_exits_2_so_a_chain_cannot_read_it_as_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The audit's rule, one surface over: the page was honest, the code was not.

    `sql` printed "no lake data yet" and exited 0, so a `|| fail` chain was green
    on a machine that had never recorded anything.
    """
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "no-lake", "sql", "SELECT 1")
    assert rc == 2
    assert "no lake data yet" in out
    assert str(_lake_file(tmp_path / "no-lake")) in out
    assert err == ""


def test_friction_that_files_nothing_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "vis", "friction")
    assert rc == 2
    assert out == ""
    assert "nothing filed" in err
    assert str(_lake_file(tmp_path / "vis")) in err


def test_pr_comment_without_a_pr_and_without_a_run_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed_empty_lake(tmp_path, monkeypatch)
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "vis", "pr-comment")
    assert rc == 2
    assert out == ""  # no empty marker block printed
    assert "--pr" in err and str(_lake_file(tmp_path / "vis")) in err


def test_ingest_names_the_lake_it_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rc, out, err = _run_cli(capsys, monkeypatch, tmp_path / "vis", "ingest")
    assert rc == 0
    assert "ingested=0 receipts=0 spans=0 pruned=0" in out
    assert str(_lake_file(tmp_path / "vis")) in _source_line(out)
    assert err == ""


@pytest.mark.parametrize("arm", ["missing-lake", "empty-lake"])
def test_every_bare_command_and_route_is_usage_or_names_its_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], arm: str
) -> None:
    """The audit: a future route cannot be added without this contract."""
    from tools.test_visibility import cli
    from tools.test_visibility.agentloop import ROUTES

    home = tmp_path / arm
    if arm == "empty-lake":
        _seed_empty_lake(tmp_path, monkeypatch)
        home = tmp_path / "vis"
    silent: list[str] = []
    for name in sorted(set(cli.COMMANDS) | set(ROUTES)):
        rc, out, err = _run_cli(capsys, monkeypatch, home, name)
        if rc == 2:
            if not err.strip():
                silent.append(f"{name}: rc 2 with no message")
        elif rc == 0:
            if not any(line.startswith("_Source:") for line in out.splitlines()):
                silent.append(f"{name}: rc 0 without a _Source: line")
        else:
            silent.append(f"{name}: rc {rc} (only 0 with a source line, or 2, is a verdict)")
    assert silent == []


def test_agent_routes_dispatch_generically_from_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """observe <route> needs no COMMANDS entry: agentloop.ROUTES is the registry."""
    _seed_empty_lake(tmp_path, monkeypatch)  # a route with no lake is a usage error now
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
