"""Exercise the real Make/npm verification graph with harmless command stubs."""

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("fail", ["", "pytest-slow", "test"])
def test_full_graph_runs_suites_once_and_stops_on_failure(tmp_path: Path, fail: str) -> None:
    log = tmp_path / "calls"
    stub = tmp_path / "uv"
    stub.write_text("""#!/bin/sh
case "$*" in
  *pytest*'not slow'*) phase=pytest-fast ;;
  *pytest*' -m slow'*) phase=pytest-slow ;;
  *) phase=other ;;
esac
echo "$phase" >> "$CALLS"
[ "$phase" != "$FAIL" ]
""")
    stub.chmod(0o755)
    npm = tmp_path / "npm"
    npm.write_text("""#!/bin/sh
case "$*" in
  'run check') phase=check ;;
  'run test') phase=test ;;
  *) phase=unexpected ;;
esac
echo "$phase" >> "$CALLS"
[ "$phase" != "$FAIL" ]
""")
    npm.chmod(0o755)
    env = os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}", "CALLS": str(log), "FAIL": fail}
    result = subprocess.run(
        ["make", "verify-full"], cwd=ROOT, env=env, capture_output=True, text=True
    )
    calls = log.read_text().splitlines()
    assert calls.count("pytest-fast") == 1
    assert calls.count("pytest-slow") == 1
    if fail == "pytest-slow":
        assert result.returncode != 0 and "test" not in calls
    else:
        assert calls.count("test") == 1
        assert (result.returncode == 0) == (not fail)


def test_frontend_scripts_run_each_suite_once_without_install() -> None:
    scripts = json.loads((ROOT / "frontend/package.json").read_text())["scripts"]
    assert scripts["test"] == "npm run test:unit -- --run && npm run test:e2e"
    assert scripts["test:e2e"] == "playwright test"
    assert scripts["test:e2e:smoke"] == "playwright test --grep @smoke"
    assert "playwright install" in scripts["test:e2e:install"]


def _run_commands(workflow: Path) -> list[str]:
    """The single-line `run:` commands of a workflow (a `run: |` block reads `|`)."""
    return [
        line.split("run:", 1)[1].strip()
        for line in workflow.read_text().splitlines()
        if line.strip().startswith("run:")
    ]


def test_push_runs_the_smoke_subset_and_the_nightly_runs_the_rest() -> None:
    # ADR-0034: `make verify-full` is the proof for a change. CI's job is an
    # early signal on a push and a second environment at night, so neither
    # workflow may run the other's selection — two selectors is one definition
    # too many, and `test:e2e:smoke` contains `test:e2e` as a prefix.
    verify = ROOT / ".github/workflows/verify.yml"
    assert "npm run test:e2e:smoke" in _run_commands(verify)
    assert "npm run test:e2e\n" not in verify.read_text()

    nightly = ROOT / ".github/workflows/nightly.yml"
    assert "npm run test:e2e" in _run_commands(nightly)
    assert "npm run test:e2e:smoke" not in _run_commands(nightly)
    assert "cron:" in nightly.read_text()
    assert "workflow_dispatch:" in nightly.read_text()


def test_explicit_browser_setup_calls_install(tmp_path: Path) -> None:
    npm = tmp_path / "npm"
    npm.write_text('#!/bin/sh\necho "$*" > "$CALLS"\n')
    npm.chmod(0o755)
    log = tmp_path / "calls"
    result = subprocess.run(
        ["make", "setup-browsers"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}", "CALLS": str(log)},
    )
    assert result.returncode == 0
    assert log.read_text().strip() == "run test:e2e:install"
