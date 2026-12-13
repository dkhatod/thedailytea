"""Exercise the real Make/npm verification graph with harmless command stubs."""

import json
import os
import re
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


def _nightly_job(job: str) -> str:
    """One job's section of nightly.yml: its header to the next job (or EOF)."""
    text = (ROOT / ".github/workflows/nightly.yml").read_text()
    match = re.search(rf"^  {job}:\n.*?^(?=  [\w-]+:\n|\Z)", text, re.M | re.S)
    assert match, job
    return match.group(0)


def test_nightly_coverage_job_runs_backend_tests_observed() -> None:
    # Per-test coverage is nightly-only and opt-in: the env flag must ride the
    # observed run, and the selection is the fast backend suite (the lane
    # nightly did not run at all before -- e2e is the browser layer's).
    section = _nightly_job("coverage")
    assert "TDT_COVERAGE_NIGHTLY=1" in section
    assert "observe run nightly-coverage" in section
    assert "uv run pytest backend/tests -q" in section
    assert '-m "not slow" -n auto --dist loadfile -p no:randomly' in section
    assert "uv sync --locked" in section
    # Verify.yml's backend Postgres shape, not a bare runner: DB-backed fast
    # tests skip without TEST_DATABASE_URL, and their lines would then read
    # as uncovered in the lake this job exists to fill.
    assert "image: postgres:17" in section
    assert "TEST_DATABASE_URL" in section
    # Deferred verdict, as in verify.yml: the observed rc is captured so the
    # artifact upload still runs, and the final gate fails with it.
    assert "NIGHTLY_COVERAGE_RC" in section


def test_nightly_coverage_uploads_narrowed_visibility_artifact() -> None:
    # Same narrowed paths verify.yml uploads (per-run evidence + the lake),
    # never the whole runs/ tree or the native event store (size/privacy).
    section = _nightly_job("coverage")
    assert "actions/upload-artifact@" in section
    for name in ("events.jsonl", "manifest.json", "snapshot.json", "summary.json"):
        assert f".cache/tdt-visibility/runs/*/{name}" in section
    assert ".cache/tdt-visibility/visibility.duckdb" in section
    assert "native/" not in section
    assert "runs/**" not in (ROOT / ".github/workflows/nightly.yml").read_text()
    assert "retention-days: 14" in section
    assert "if: always()" in section


def test_nightly_drills_job_runs_full_drills_against_postgres() -> None:
    # D4 (drifted DB) is the drill that needs a reachable Postgres, so the
    # job carries verify.yml's service instead of splitting D4 away: a
    # nightly that quietly skips the DB-drift proof proves less than it says.
    section = _nightly_job("drills")
    assert "run: make drills" in section
    assert "image: postgres:17" in section
    assert "pg_isready -U dailytea" in section
    assert "TEST_DATABASE_URL" in section
    # run_drills.py derives REPO from __file__; a machine-bound checkout
    # path in the job (or the script) means the drills only run on one
    # laptop. Pinned absent on both sides.
    assert "/Users/dkat/Documents/cs/tea-pgstack" not in section
    drills_script = (ROOT / "scripts" / "run_drills.py").read_text()
    assert "/Users/dkat/Documents/cs/tea-pgstack" not in drills_script


def test_nightly_actions_are_pinned_to_full_shas() -> None:
    # Zizmor discipline, copied from verify.yml: every action (including the
    # new jobs') is pinned to the full commit SHA, never a moving tag.
    text = (ROOT / ".github/workflows/nightly.yml").read_text()
    uses = re.findall(r"uses:\s*\S+@(\S+)", text)
    assert uses
    for ref in uses:
        assert re.fullmatch(r"[0-9a-f]{40}", ref), ref


def test_nightly_e2e_and_verify_shapes_survive_new_jobs() -> None:
    # Diff scope: the new jobs parallel the existing lanes, never rewire them.
    e2e = _nightly_job("e2e")
    assert "npm run test:e2e" in e2e
    assert "test:e2e:smoke" not in e2e
    assert "playwright install --with-deps chromium webkit" in e2e
    verify = (ROOT / ".github/workflows/verify.yml").read_text()
    assert "observe run ci-backend" in verify
    assert "npm run test:e2e:smoke" in verify
    assert "make test-env-stripped" in verify
