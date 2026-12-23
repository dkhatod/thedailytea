"""Falsifiers for the tracked observer CLI: pytest path stays adapter-free.

The tests drive the public `cli.main` surface in a fresh interpreter so the
import graph is measured for the process that actually answers a pytest run.
No gate or product suite is touched.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOL_DIR = ROOT / "tools"
# Appended, not inserted at 0: `harness/bin/harness.py` would shadow the `harness` package,
# and a full-directory run then cannot import `harness.core` (13 Dec).
sys.path.append(str(ROOT))
PY = Path(sys.executable)
FORBIDDEN = (
    "tools.test_visibility.playwright",
    "tools.test_visibility.pwsummary",
    "tools.test_visibility.vitest",
    "tools.test_visibility.vtsummary",
    "tools.test_visibility.ports",
    "tools.test_visibility.playwright_runner",
    "tools.test_visibility.vitest_runner",
    "tools.test_visibility.vitest_adapter",
)
# What the default post-run lake upkeep legitimately loads: cli._auto_ingest
# imports the lake chain in-process after the observed run finishes, and the
# chain reaches vitest.py for name fingerprints (lake_vitest_ingest). Presence
# after the run is therefore not an adapter leak; the adapter modules below
# must never load on a pytest-path run, at startup or before auto-ingest.
LAKE_CHAIN = (
    "tools.test_visibility.coverage_collect",
    "tools.test_visibility.federation",
    "tools.test_visibility.lake",
    "tools.test_visibility.lake_ingest",
    "tools.test_visibility.lake_vitest_ingest",
    "tools.test_visibility.vitest",
    "duckdb",
)
ADAPTERS = tuple(name for name in FORBIDDEN if name != "tools.test_visibility.vitest")
WATCHED = tuple(dict.fromkeys((*FORBIDDEN, *LAKE_CHAIN)))
WATCHED_SCRIPT_LIST = repr(list(WATCHED))


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "test_split.py").write_text("def test_ok():\n    assert True\n")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.email=pilot@example.invalid",
            "-c",
            "user.name=Pilot",
            "commit",
            "-qm",
            "base",
        ],
        cwd=repo,
        check=True,
    )
    return repo


def probe(tmp_path: Path, script: str, *, runner_args: tuple[str, ...] = ()) -> dict:
    env = dict(os.environ)
    env["VISIBILITY_HOME"] = str(tmp_path / "runs")
    env.pop("TDT_RUN_DIR", None)
    result = subprocess.run(
        [str(PY), "-c", script, str(ROOT), *runner_args],
        cwd=tmp_path / "repo",
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    lines = [line for line in result.stdout.splitlines() if line.startswith("PROBE_JSON=")]
    assert lines, result.stdout + result.stderr
    return {
        **json.loads(lines[-1].removeprefix("PROBE_JSON=")),
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def assert_run_isolated(result: dict) -> None:
    """Startup and the moment before auto-ingest load no adapter or lake
    module; after the run only the lake chain may appear. `pre_ingest` is
    None if auto-ingest never ran, which fails loudly instead of passing
    vacuously."""
    assert result["startup"] == []
    assert result["pre_ingest"] == []
    assert set(result["loaded"]) <= set(LAKE_CHAIN)
    assert not set(result["loaded"]) & set(ADAPTERS)


IMPORT_SCRIPT = f"""
import json, sys
sys.path.insert(0, sys.argv[1])
from tools.test_visibility import cli
loaded = sorted(name for name in {WATCHED_SCRIPT_LIST} if name in sys.modules)
print("PROBE_JSON=" + json.dumps({{"loaded": loaded, "usage": cli.USAGE}}))
"""

RUN_SCRIPT = f"""
import json, sys
sys.path.insert(0, sys.argv[1])
from tools.test_visibility import cli
def watched():
    return sorted(name for name in {WATCHED_SCRIPT_LIST} if name in sys.modules)
startup = watched()
pre_ingest = None
real_auto_ingest = cli._auto_ingest
def capturing_auto_ingest():
    global pre_ingest
    pre_ingest = watched()
    return real_auto_ingest()
cli._auto_ingest = capturing_auto_ingest
rc = cli.main(["run", "split", *sys.argv[2:], "--", sys.executable,
               "-m", "pytest", "-q"])
print("PROBE_JSON=" + json.dumps(
    {{"loaded": watched(), "startup": startup, "pre_ingest": pre_ingest, "rc": rc}}))
"""

CIRCLE_SCRIPT = """
import json, sys
sys.path.insert(0, sys.argv[1])
names = ["summary", "cli", "pytest_plugin", "render_markdown", "reason_codes",
         "run_core", "pytest_runner", "binding", "native", "common", "options"]
loaded = []
for name in names:
    __import__("tools.test_visibility." + name)
    loaded.append(name)
print("PROBE_JSON=" + json.dumps({"loaded": loaded}))
"""


def test_importing_cli_loads_no_adapter_module(tmp_path: Path) -> None:
    make_repo(tmp_path)
    result = probe(tmp_path, IMPORT_SCRIPT)
    # Startup laziness covers the lake chain too: importing cli pulls neither.
    assert result["loaded"] == []
    assert "observe run <stage>" in result["usage"]


@pytest.mark.parametrize("runner_args", [(), ("--runner", "pytest")])
def test_pytest_run_loads_no_adapter_module(tmp_path: Path, runner_args: tuple[str, ...]) -> None:
    make_repo(tmp_path)
    result = probe(tmp_path, RUN_SCRIPT, runner_args=runner_args)
    assert result["rc"] == 0, result["stderr"] + result["stdout"]
    assert_run_isolated(result)


def test_core_modules_import_in_any_order_without_a_cycle(tmp_path: Path) -> None:
    make_repo(tmp_path)
    result = probe(tmp_path, CIRCLE_SCRIPT)
    assert len(result["loaded"]) == 11


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        ([], "usage: observe run <stage>"),
        (["bogus"], "usage: observe run <stage>"),
        (["show"], "usage: observe run <stage>"),
        (["show", "bad!id"], "observer error: invalid run id"),
        (
            ["show", "20260101T000000-deadbeef"],
            "observer error: unknown run 20260101T000000-deadbeef",
        ),
    ],
)
def test_cli_argv_and_help_errors_are_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str], message: str
) -> None:
    from tools.test_visibility import cli

    assert cli.main(argv) == 2
    captured = capsys.readouterr()
    assert message in captured.err


def test_unknown_runner_fails_closed_without_adapter_imports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from tools.test_visibility import cli

    # monkeypatch, not os.environ: a bare assignment leaked the parameter into every
    # later test in the same process (test_visibility_lake's parameters probe failed
    # only when these files ran together in one process).
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    assert cli.main(["run", "split", "--runner", "nope", "--", "true"]) == 2
    assert "observer error: unknown runner: nope" in capsys.readouterr().err


FORBIDDEN_SCRIPT_LIST = repr(list(FORBIDDEN))

ROOT_SCRIPT = """
import json, os, sys
from pathlib import Path
os.environ.pop("VISIBILITY_HOME", None)
os.environ.pop("TDT_RUN_DIR", None)
sys.path.insert(0, sys.argv[1])
from tools.test_visibility import common, home
expected = home.shared_checkout() / ".cache" / "tdt-visibility" / "runs"
before = expected.exists()
root = home.run_root()
after = root.exists()
print("PROBE_JSON=" + json.dumps({"root": str(root), "before": before, "after": after}))
"""

SHOW_SCRIPT = f"""
import json, sys
sys.path.insert(0, sys.argv[1])
from tools.test_visibility import cli
rc = cli.main(["show", sys.argv[2], "--json"])
loaded = sorted(name for name in {FORBIDDEN_SCRIPT_LIST} if name in sys.modules)
with open(sys.argv[3], "w", encoding="utf-8") as handle:
    json.dump({{"rc": rc, "loaded": loaded}}, handle)
"""

LIBRARY_SCRIPT = f"""
import json, sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from tools.test_visibility.render_markdown import render_for_run
run = Path(sys.argv[2])
run.mkdir(parents=True, exist_ok=True)
(run / "manifest.json").write_text(
    json.dumps({{"runner": "vitest", "renderer": {{"version": "3"}}}})
)
summary = {{
    "verdict": "green", "stage": "vitest", "wall_ms": 1000,
    "renderer": {{"version": "3"}}, "raw_digest": "abcdef123456",
    "counts": {{"passed": 1, "failed": 0, "unknown": 0}},
}}
text = render_for_run(summary, run)
loaded = sorted(name for name in {FORBIDDEN_SCRIPT_LIST} if name in sys.modules)
print("PROBE_JSON=" + json.dumps(
    {{"text": text, "loaded": loaded, "paths": sys.path}}
))
"""


def fresh_show_probe(tmp_path: Path, ref: str) -> dict:
    """Keep CLI stdout separate from the fresh interpreter's module probe."""
    info = tmp_path / f"show-{ref.replace('/', '_')}.json"
    env = dict(os.environ)
    env["VISIBILITY_HOME"] = str(tmp_path / "runs")
    env.pop("TDT_RUN_DIR", None)
    result = subprocess.run(
        [str(PY), "-c", SHOW_SCRIPT, str(ROOT), ref, str(info)],
        cwd=tmp_path / "repo",
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return {
        **json.loads(info.read_text(encoding="utf-8")),
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode,
    }


def current_manifest(tmp_path: Path) -> dict:
    run_id = (tmp_path / "runs" / "CURRENT").read_text(encoding="utf-8").strip()
    path = tmp_path / "runs" / run_id / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def current_summary(tmp_path: Path) -> dict:
    run_id = (tmp_path / "runs" / "CURRENT").read_text(encoding="utf-8").strip()
    path = tmp_path / "runs" / run_id / "summary.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_default_run_root_is_the_shared_checkouts_and_ignored(tmp_path: Path) -> None:
    """A worktree's default is the clone's lake, git-ignored, and probing creates nothing."""
    from tools.test_visibility import home

    make_repo(tmp_path)
    result = probe(tmp_path, ROOT_SCRIPT)
    shared = home.shared_checkout(ROOT)
    assert Path(result["root"]) == shared / ".cache" / "tdt-visibility" / "runs"
    assert result["before"] == result["after"], "probing run_root must not create the run root"
    argv = ["git", "-C", str(shared), "check-ignore", "-q", ".cache/tdt-visibility/runs"]
    ignored = subprocess.run(argv, capture_output=True, text=True, check=False)
    assert ignored.returncode == 0, ignored.stderr


def test_explicit_playwright_run_refuses_structurally(tmp_path: Path) -> None:
    make_repo(tmp_path)
    result = probe(
        tmp_path,
        RUN_SCRIPT,
        runner_args=("--runner", "playwright", "--playwright-mode", "discovery"),
    )
    assert result["returncode"] == 0, result["stderr"]
    assert result["rc"] == 2
    assert_run_isolated(result)
    assert "observer error: runner_unavailable" in result["stderr"]
    assert "Traceback" not in result["stderr"]
    block = result["stderr"].splitlines()
    assert len(block) <= 7, block
    assert any(line.startswith("verdict=unknown") for line in block), block
    assert '"code":"runner_unavailable"' in result["stderr"]
    assert 'issues=["setup_error"]' in result["stderr"]
    assert "summary=" in result["stderr"]
    pointer = stage_pointer(tmp_path, "split")
    assert pointer["verdict"] == "unknown"
    assert pointer["rc"] == 2
    summary = current_summary(tmp_path)
    assert summary["reason"] == {
        "kind": "runner",
        "code": "runner_unavailable",
        "params": {"runner": "playwright"},
    }
    assert summary["verdict"] == "unknown"
    assert summary["observer_error"] == "CommandShapeError"


def test_explicit_vitest_run_without_vitest_token_refuses_after_lazy_adapter_import(
    tmp_path: Path,
) -> None:
    # RUN_SCRIPT's child is a pytest command: the lifted vitest runner must
    # import its adapter lazily, then refuse the shape by name (rc 2).
    make_repo(tmp_path)
    result = probe(
        tmp_path,
        RUN_SCRIPT,
        runner_args=("--runner", "vitest", "--vitest-mode", "discovery"),
    )
    assert result["returncode"] == 0, result["stderr"]
    assert result["rc"] == 2
    # The adapter loads lazily during the run, not at cli import/startup.
    assert result["startup"] == []
    assert {"tools.test_visibility.vitest_adapter", "tools.test_visibility.vitest"} <= set(
        result["pre_ingest"]
    )
    assert {"tools.test_visibility.vitest_adapter", "tools.test_visibility.vitest"} <= set(
        result["loaded"]
    )
    assert "observer error: vitest_token_missing" in result["stderr"]
    assert "Traceback" not in result["stderr"]
    block = result["stderr"].splitlines()
    assert len(block) <= 7, block
    assert any(line.startswith("verdict=unknown") for line in block), block
    assert '"code":"vitest_token_missing"' in result["stderr"]
    assert 'issues=["setup_error"]' in result["stderr"]
    assert "summary=" in result["stderr"]
    pointer = stage_pointer(tmp_path, "split")
    assert pointer["verdict"] == "unknown"
    assert pointer["rc"] == 2
    summary = current_summary(tmp_path)
    assert summary["reason"] == {
        "kind": "command_shape",
        "code": "vitest_token_missing",
        "params": {"runner": "vitest"},
    }
    assert summary["verdict"] == "unknown"
    assert summary["observer_error"] == "CommandShapeError"


def test_default_auto_run_is_rc0_without_adapter_imports(tmp_path: Path) -> None:
    make_repo(tmp_path)
    result = probe(tmp_path, RUN_SCRIPT)
    assert result["rc"] == 0, result["stdout"] + result["stderr"]
    assert_run_isolated(result)
    assert current_manifest(tmp_path)["runner"] == "pytest"


def test_show_refuses_playwright_but_shows_vitest_structurally(tmp_path: Path) -> None:
    make_repo(tmp_path)
    runs = tmp_path / "runs"
    runs.mkdir()
    refs = {"playwright": "20260101T000000-a1", "vitest": "20260101T000000-b2"}
    for runner, ref in refs.items():
        (runs / ref).mkdir()
        (runs / ref / "manifest.json").write_text(
            json.dumps({"runner": runner}) + "\n", encoding="utf-8"
        )
    pytest_ref = "20260101T000000-c3"
    (runs / pytest_ref).mkdir()
    (runs / pytest_ref / "manifest.json").write_text(
        json.dumps({"runner": "pytest", "renderer": {"version": "1"}}) + "\n",
        encoding="utf-8",
    )
    # The setup-error shape from run_core.py: no manifest, only a summary.
    manifestless = "20260101T000000-d4"
    (runs / manifestless).mkdir()
    (runs / manifestless / "summary.json").write_text(
        json.dumps({"schema": 1, "issues": ["setup_error"]}) + "\n",
        encoding="utf-8",
    )
    (runs / "CURRENT").write_text(manifestless + "\n", encoding="utf-8")

    result = fresh_show_probe(tmp_path, refs["playwright"])
    assert result["returncode"] == 0, result["stderr"]
    assert result["rc"] == 2
    assert result["stdout"] == ""
    assert result["loaded"] == []
    assert "Traceback" not in result["stderr"]
    assert json.loads(result["stderr"]) == {
        "reason": {
            "kind": "manifest",
            "code": "runner_unavailable",
            "params": {"runner": "playwright"},
        }
    }

    # Vitest manifests show through the summary builder (adapter modules
    # load only on this path); a bare synthetic manifest is unknown, never
    # refused.
    vitest_result = fresh_show_probe(tmp_path, refs["vitest"])
    assert vitest_result["returncode"] == 0, vitest_result["stderr"]
    assert vitest_result["rc"] == 0
    assert vitest_result["loaded"] == [
        "tools.test_visibility.vitest",
        "tools.test_visibility.vtsummary",
    ]
    assert "Traceback" not in vitest_result["stderr"]
    vitest_summary = json.loads(vitest_result["stdout"])
    assert vitest_summary["verdict"] == "unknown"
    assert "renderer_unsupported" in vitest_summary["issues"]

    control = fresh_show_probe(tmp_path, "current")
    assert control["returncode"] == 0, control["stderr"]
    assert control["rc"] == 0
    assert "manifest_unreadable" in control["stdout"]
    assert "stale" in control["stdout"]
    assert "Traceback" not in control["stderr"]
    assert control["loaded"] == []

    pytest_control = fresh_show_probe(tmp_path, pytest_ref)
    assert pytest_control["returncode"] == 0, pytest_control["stderr"]
    assert pytest_control["rc"] == 0
    assert json.loads(pytest_control["stdout"])
    assert pytest_control["loaded"] == []


def test_forced_pytest_runner_without_token_raises_structured_shape_error(
    tmp_path: Path,
) -> None:
    from tools.test_visibility.binding import CommandShapeError, inspect_command

    native = tmp_path / "pytest.xml"
    reason = {
        "kind": "command_shape",
        "code": "pytest_token_missing",
        "params": {"runner": "pytest"},
    }
    with pytest.raises(CommandShapeError) as caught:
        inspect_command(["true"], native, runner="pytest")
    assert caught.value.reason == reason
    # The token guard precedes the --junitxml conflict check.
    with pytest.raises(CommandShapeError) as conflict:
        inspect_command(["true", "--junitxml=/tmp/other.xml"], native, runner="pytest")
    assert conflict.value.reason == reason


def test_forced_pytest_runner_without_token_publishes_structured_rc2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from tools.test_visibility import cli

    monkeypatch.chdir(make_repo(tmp_path))
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv("TDT_RUN_DIR", raising=False)
    assert cli.main(["run", "split", "--runner", "pytest", "--", "true"]) == 2
    captured = capsys.readouterr()
    assert "observer error: pytest_token_missing" in captured.err
    assert "Traceback" not in captured.err
    summary = current_summary(tmp_path)
    assert summary["verdict"] == "unknown"
    assert summary["observer_error"] == "CommandShapeError"
    assert summary["reason"] == {
        "kind": "command_shape",
        "code": "pytest_token_missing",
        "params": {"runner": "pytest"},
    }
    assert summary["counts"]["unknown"] == 1
    assert summary["issues"] == ["setup_error"]

    # A real pytest token under the same forced runner is unchanged.
    assert (
        cli.main(
            [
                "run",
                "split",
                "--runner",
                "pytest",
                "--",
                sys.executable,
                "-m",
                "pytest",
                "-q",
            ]
        )
        == 0
    )
    capsys.readouterr()
    # The library's auto shape stays generic: only the CLI default normalizes.
    from tools.test_visibility.binding import inspect_command

    info = inspect_command(["true"], tmp_path / "generic.xml")
    assert info.is_pytest is False
    assert info.runner == "generic"


def test_non_vitest_manifest_publishes_empty_vitest_object(tmp_path: Path) -> None:
    make_repo(tmp_path)
    result = probe(tmp_path, RUN_SCRIPT)
    assert result["rc"] == 0, result["stdout"] + result["stderr"]
    assert_run_isolated(result)  # fresh interpreter, order-independent
    vitest = current_manifest(tmp_path)["vitest"]
    assert vitest == {}
    assert "signature" not in vitest
    assert "version" not in vitest


def test_vitest_renderer_from_vendored_modules_is_self_contained(
    tmp_path: Path,
) -> None:
    make_repo(tmp_path)
    result = probe(tmp_path, LIBRARY_SCRIPT, runner_args=(str(tmp_path / "library-run"),))
    assert "renderer=v3" in result["text"]
    assert result["loaded"] == [
        "tools.test_visibility.vitest",
        "tools.test_visibility.vtsummary",
    ]
    assert all("harness-local" not in path for path in result["paths"])


OBSERVE = TOOL_DIR / "observe"
BODY_MARKER = "SECRET_ITEM_BODY_compact"


def direct_run(
    tmp_path: Path,
    stage: str,
    *options: str,
    command: tuple[str, ...] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Drive the public wrapper without a fresh-interpreter probe banner."""
    env = dict(os.environ)
    env["VISIBILITY_HOME"] = str(tmp_path / "runs")
    env.pop("TDT_RUN_DIR", None)
    args = (
        str(PY),
        str(OBSERVE),
        "run",
        stage,
        *options,
        "--",
        *(command or (str(PY), "-m", "pytest", "-q")),
    )
    return subprocess.run(
        args,
        cwd=tmp_path / "repo",
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def stage_pointer(tmp_path: Path, stage: str) -> dict:
    path = tmp_path / "runs" / "last" / f"{stage}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def assert_last_pointer(pointer: dict, *, run_id: str, verdict: str, rc: int) -> None:
    assert set(pointer) >= {
        "run",
        "verdict",
        "rc",
        "started_utc",
        "ended_utc",
        "summary_path",
        "native_junit_path",
    }
    assert pointer["run"] == run_id
    assert pointer["verdict"] == verdict
    assert pointer["rc"] == rc
    assert pointer["started_utc"].endswith("Z")
    assert pointer["ended_utc"].endswith("Z")
    summary_path = Path(pointer["summary_path"])
    native_path = Path(pointer["native_junit_path"])
    assert summary_path.is_file(), summary_path
    assert native_path.is_file(), native_path
    assert summary_path.name == "summary.json"
    assert native_path.name == "pytest.xml"
    assert summary_path.parent == native_path.parents[1]


def test_green_run_prints_only_one_line_and_publishes_last_pointer(
    tmp_path: Path,
) -> None:
    make_repo(tmp_path)
    result = direct_run(tmp_path, "compact-green")
    assert result.returncode == 0, result.stdout + result.stderr

    lines = result.stdout.splitlines()
    assert len(lines) == 1, lines
    run_id, verdict, wall = lines[0].split()[:3]
    assert verdict == "green"
    assert wall.endswith("ms") and wall[:-2].isdigit()
    assert lines[0].endswith(" blobs: 0 recorded (clean tree)"), lines[0]
    assert result.stderr == "", result.stderr
    assert_last_pointer(
        stage_pointer(tmp_path, "compact-green"),
        run_id=run_id,
        verdict="green",
        rc=0,
    )


def test_red_run_stderr_is_compact_and_pointer_binds_summary(
    tmp_path: Path,
) -> None:
    repo = make_repo(tmp_path)
    (repo / "test_split.py").write_text(
        f"SECRET = {BODY_MARKER!r}\n"
        "def test_fails():\n"
        '    assert False, "failure body " + SECRET\n'
        "def test_after():\n"
        "    assert True\n",
        encoding="utf-8",
    )
    result = direct_run(tmp_path, "compact-red")
    assert result.returncode == 1, result.stdout + result.stderr

    lines = result.stdout.splitlines()
    assert len(lines) == 1, lines
    run_id, verdict, wall = lines[0].split()[:3]
    assert verdict == "red"
    assert wall.endswith("ms")
    assert " blobs: " in lines[0], lines[0]

    block = result.stderr.splitlines()
    assert len(block) <= 7, block
    assert "verdict=red" in result.stderr
    assert '"passed":1' in result.stderr
    assert '"failed":1' in result.stderr
    assert "failure=" in result.stderr
    assert '"file":"test_split.py"' in result.stderr
    assert '"code":"assertion"' in result.stderr
    assert "issues=[]" in result.stderr
    run_path = tmp_path / "runs" / run_id
    assert f"summary={run_path / 'summary.json'}" in result.stderr
    assert BODY_MARKER not in result.stderr

    assert_last_pointer(
        stage_pointer(tmp_path, "compact-red"),
        run_id=run_id,
        verdict="red",
        rc=1,
    )


def test_publish_prunes_old_runs_but_keeps_stage_pointer_targets(
    tmp_path: Path,
) -> None:
    make_repo(tmp_path)
    root = tmp_path / "runs"
    (root / "last").mkdir(parents=True)
    names = [f"20260101T000000-{index:010x}" for index in range(22)]
    for name in names:
        (root / name / "native").mkdir(parents=True)
        (root / name / "logs").mkdir()
    for stage, name in (("keep-a", names[0]), ("keep-b", names[1])):
        (root / "last" / f"{stage}.json").write_text(
            json.dumps({"run": name, "verdict": "green"}), encoding="utf-8"
        )

    result = direct_run(tmp_path, "prune")
    assert result.returncode == 0, result.stdout + result.stderr
    run_id = result.stdout.split()[0]

    assert (root / run_id).is_dir()
    assert (root / names[0]).is_dir()
    assert (root / names[1]).is_dir()
    assert not (root / names[2]).exists()
    runs = [
        path
        for path in root.iterdir()
        if path.is_dir() and (path / "native").is_dir() and (path / "logs").is_dir()
    ]
    assert len(runs) <= 20, len(runs)
    assert_last_pointer(
        stage_pointer(tmp_path, "prune"),
        run_id=run_id,
        verdict="green",
        rc=0,
    )
