"""End-to-end falsifiers for observed Vitest runs (real vitest 5.1.2).

Drives the public `observe run` / `observe show` surface against a tiny
throwaway Vitest suite in a tmp repo (node_modules symlinked from the
tracked frontend). The execute-mode run must land red in the summary and
in the lake with the observer reporter's skip note and attempt counts.
Nothing here touches a gate or the project suites.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
FRONTEND_NODE_MODULES = ROOT / "frontend" / "node_modules"
sys.path.insert(0, str(TOOL_DIR))

SKIP_NOTE = "not today: upstream flaky"

SAMPLE_SUITE = """\
import { describe, expect, it } from "vitest";

describe("suite", () => {
  it("passes", () => {
    expect(1).toBe(1);
  });
  it("fails", () => {
    expect(1).toBe(2);
  });
  it("skips with note", (ctx) => {
    ctx.skip("not today: upstream flaky");
  });
});
"""

EXTRA_SUITE = """\
import { describe, expect, it } from "vitest";

describe("extra", () => {
  it("passes too", () => {
    expect(2).toBe(2);
  });
});
"""

# Verbatim stdout of `vitest list sample.test.ts` from vitest 5.1.2
# (frontend/node_modules, captured 2026-12-13 on a three-test suite).
# The adapter's discovery synthesis parses exactly this shape: vitest
# 5.1.2 emits no JSON list and no task locations through any reporter.
LIST_STDOUT_5_1_2 = (
    "sample.test.ts > suite > passes\n"
    "sample.test.ts > suite > fails\n"
    "sample.test.ts > suite > skips with note\n"
)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    (repo / "sample.test.ts").write_text(SAMPLE_SUITE, encoding="utf-8")
    (repo / "extra.test.ts").write_text(EXTRA_SUITE, encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(
        repo,
        "-c",
        "user.email=pilot@example.invalid",
        "-c",
        "user.name=Pilot",
        "commit",
        "-qm",
        "base",
    )
    (repo / "node_modules").symlink_to(FRONTEND_NODE_MODULES, target_is_directory=True)
    return repo


def observer_env(tmp_path: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(tmp_path / "runs")
    for name in ("TDT_RUN_DIR", "TDT_VITEST_NODE_VERSION"):
        env.pop(name, None)
    for name in [key for key in env if key.startswith("TDTOBS_")]:
        env.pop(name)
    if extra:
        env.update(extra)
    return env


def observe(
    repo: Path,
    tmp_path: Path,
    args: Sequence[str],
    *,
    extra_env: dict[str, str] | None = None,
    timeout: int = 180,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(OBSERVE), *args],
        cwd=repo,
        env=observer_env(tmp_path, extra_env),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def observe_vitest(
    repo: Path,
    tmp_path: Path,
    mode: str,
    command: Sequence[str],
    *,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return observe(
        repo,
        tmp_path,
        ["run", "vitest-smoke", "--runner", "vitest", "--vitest-mode", mode, "--", *command],
        extra_env=extra_env,
    )


def current_run_dir(tmp_path: Path) -> Path:
    run_id = (tmp_path / "runs" / "CURRENT").read_text(encoding="utf-8").strip()
    return tmp_path / "runs" / run_id


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_vitest_execute_run_is_red_in_summary_show_and_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tdt_test_visibility import lake

    repo = make_repo(tmp_path)
    result = observe_vitest(repo, tmp_path, "execute", ["npx", "vitest", "run"])
    assert result.returncode == 1, result.stdout + result.stderr

    run_path = current_run_dir(tmp_path)
    summary = read_json(run_path / "summary.json")
    assert summary["verdict"] == "red"
    assert summary["issues"] == []
    assert summary["counts"] == {
        "passed": 2,
        "failed": 1,
        "skipped": 1,
        "xfail": 0,
        "not_run": 0,
        "still_running": 0,
        "killed": 0,
        "unknown": 0,
        "todo": 0,
        "flaky": 0,
        "setup_rows": 0,
        "pending_observed": 0,
    }
    assert summary["coverage"]["discovered"] == 4

    pointer = read_json(tmp_path / "runs" / "last" / "vitest-smoke.json")
    assert pointer["verdict"] == "red"
    assert pointer["rc"] == 1
    assert pointer["run"] == run_path.name

    manifest = read_json(run_path / "manifest.json")
    assert manifest["runner"] == "vitest"
    assert manifest["vitest_mode"] == "execute"
    assert manifest["renderer"] == {"version": "3"}
    assert manifest["vitest"]["versions"]["vitest"] == "5.1.2"
    assert len(manifest["selection_ids"]) == 4
    assert {entry["role"] for entry in manifest["native_files"]} >= {
        "vitest-list",
        "vitest-json",
        "vitest-junit",
    }
    for name in ("vitest-list.json", "vitest.json", "vitest.junit.xml", "vitest-observer.json"):
        assert (run_path / "native" / name).is_file(), name

    shown = observe(repo, tmp_path, ["show", "current", "--json"])
    assert shown.returncode == 0, shown.stdout + shown.stderr
    assert json.loads(shown.stdout)["verdict"] == "red"
    human = (run_path / "summary.md").read_text(encoding="utf-8")
    assert "renderer=v3" in human

    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "runs"))
    conn = lake.connect(read_only=True)
    try:
        run_row = conn.execute(
            "SELECT verdict, passed, failed, skipped, xfail FROM runs WHERE run_id = ?",
            [run_path.name],
        ).fetchone()
        assert run_row == ("red", 2, 1, 1, 0)
        rows = conn.execute(
            "SELECT file, outcome, attempt, skip_reason FROM test_results "
            "WHERE run_id = ? ORDER BY file, line",
            [run_path.name],
        ).fetchall()
    finally:
        conn.close()
    assert [row[1] for row in rows] == ["passed", "passed", "failed", "skipped"]
    assert [row[2] for row in rows] == [1, 1, 1, 1]
    assert rows[0][3] is None and rows[1][3] is None and rows[2][3] is None
    assert SKIP_NOTE in (rows[3][3] or "")


def test_vitest_discovery_mode_lists_without_executing(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    # The suite contains a failing test; discovery must not run it.
    result = observe_vitest(repo, tmp_path, "discovery", ["npx", "vitest", "run"])
    assert result.returncode == 0, result.stdout + result.stderr

    run_path = current_run_dir(tmp_path)
    summary = read_json(run_path / "summary.json")
    assert summary["verdict"] == "indeterminate"
    assert summary["coverage"]["discovered"] == 4
    assert summary["units"] == []
    manifest = read_json(run_path / "manifest.json")
    assert manifest["runner"] == "vitest"
    assert manifest["vitest_mode"] == "discovery"
    assert len(manifest["selection_ids"]) == 4
    assert (run_path / "native" / "vitest-list.json").is_file()
    assert not (run_path / "native" / "vitest.json").is_file()
    rows = read_json(run_path / "native" / "vitest-list.json")
    assert [row["name"] for row in rows if row["file"] == "sample.test.ts"] == [
        "suite > passes",
        "suite > fails",
        "suite > skips with note",
    ]


def test_vitest_blind_child_is_unknown_and_rc2_never_green(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    fake = fakebin / "vitest"
    fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake.chmod(0o755)
    env_path = f"{fakebin}{os.pathsep}{os.environ.get('PATH', '')}"
    result = observe_vitest(
        repo,
        tmp_path,
        "execute",
        ["vitest", "run", "sample.test.ts"],
        extra_env={"PATH": env_path},
    )
    assert result.returncode == 2, result.stdout + result.stderr

    run_path = current_run_dir(tmp_path)
    summary = read_json(run_path / "summary.json")
    assert summary["verdict"] == "unknown"
    assert summary["counts"]["unknown"] >= 1
    assert "native_report_missing" in summary["issues"]
    pointer = read_json(tmp_path / "runs" / "last" / "vitest-smoke.json")
    assert pointer["verdict"] == "unknown"
    assert pointer["rc"] == 2


def test_playwright_runner_still_refuses(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    result = observe(
        repo,
        tmp_path,
        ["run", "pw", "--runner", "playwright", "--playwright-mode", "execute", "--", "true"],
    )
    assert result.returncode == 2, result.stdout + result.stderr
    assert "runner_unavailable" in result.stderr
    summary = read_json(current_run_dir(tmp_path) / "summary.json")
    assert summary["verdict"] == "unknown"
    assert summary["runner"] == "playwright"


def test_adapter_units(tmp_path: Path) -> None:
    from tdt_test_visibility import vitest_adapter as adapter

    run_path = tmp_path / "run"
    execute_options = _options("execute")
    discovery_options = _options("discovery")
    assert adapter.native_path(run_path, execute_options) == (
        run_path / "native" / "vitest.junit.xml"
    )
    assert adapter.native_path(run_path, discovery_options) == (
        run_path / "native" / "vitest-list.json"
    )

    assert adapter.list_command(["npx", "vitest", "run", "sample.test.ts"]) == [
        "npx",
        "vitest",
        "list",
        "sample.test.ts",
    ]
    assert adapter.list_command(["npx", "vitest", "sample.test.ts"]) == [
        "npx",
        "vitest",
        "list",
        "sample.test.ts",
    ]
    assert adapter.list_command(["vitest", "run", "--coverage", "--retry", "2", "x.test.ts"]) == [
        "vitest",
        "list",
        "x.test.ts",
    ]
    with pytest.raises(adapter.CommandShapeError):
        adapter.require_command(["python", "-m", "pytest", "-q"])
    with pytest.raises(adapter.CommandShapeError):
        adapter.list_command(["python", "-m", "pytest"])

    versions = {"vitest": "5.1.2", "vite": "7.0.0", "node": "v20.0.0"}
    fields = adapter.manifest_fields(["npx", "vitest", "run"], versions)
    assert fields["renderer"] == {"version": "3"}
    assert fields["vitest"]["versions"] == versions
    assert fields["vitest"]["versions_digest"]
    assert {entry["role"] for entry in fields["native_files"]} == {
        "vitest-list",
        "vitest-json",
        "vitest-junit",
    }
    assert adapter.identifier("abc", versions) != adapter.identifier(
        "abc", {**versions, "node": "v22"}
    )
    assert adapter.identifier("abc", versions) == adapter.identifier("abc", dict(versions))

    env: dict[str, str] = {}
    adapter.configure_env(env, run_path)
    assert env["TDT_VITEST_OBSERVER_PATH"] == str(run_path / "native" / "vitest-observer.json")

    injected = adapter.injected_execute_command(
        ["npx", "vitest", "run", "--outputFile.json=user.json", "--reporter=json"],
        run_path,
    )
    assert "--outputFile.json=user.json" not in injected
    assert injected.count("--reporter=json") == 2
    reporters = adapter.execute_reporters(run_path)
    assert f"--outputFile.json={run_path / 'native' / 'vitest.json'}" in reporters
    assert f"--outputFile.junit={run_path / 'native' / 'vitest.junit.xml'}" in reporters
    assert any(token.endswith("vitest_reporter.mjs") for token in reporters if "reporter=" in token)


def test_list_text_fixture_matches_vitest_5_1_2_output(tmp_path: Path) -> None:
    from tdt_test_visibility import vitest_adapter as adapter

    (tmp_path / "sample.test.ts").write_text(SAMPLE_SUITE, encoding="utf-8")
    rows = adapter.rows_from_list_text(LIST_STDOUT_5_1_2, tmp_path)
    assert [row["name"] for row in rows] == [
        "suite > passes",
        "suite > fails",
        "suite > skips with note",
    ]
    assert [row["file"] for row in rows] == ["sample.test.ts"] * 3
    # it("passes" is line 4 of SAMPLE_SUITE; the quote sits at column 6.
    assert rows[0]["location"] == {"line": 4, "column": 6}
    assert rows[1]["location"]["line"] == 7
    assert rows[2]["location"]["line"] == 10


def _options(mode: str) -> Any:
    from tdt_test_visibility.options import RunOptions

    return RunOptions(runner="vitest", vitest_mode=mode)
