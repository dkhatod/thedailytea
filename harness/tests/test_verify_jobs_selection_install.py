"""The plan job computes gates and shard matrix; installs stay conditional on the selected shard."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
PLAN_STEP = "Plan base, gates and shards"
FRONTEND_STEP = "Install frontend tree (verify-changed frontend/fallback selection)"
BROWSER_STEP = "Install Chromium and WebKit (verify-changed tests-fe/fallback selection)"
WITNESS_STEP = "Verify verify-changed selection install witness"
FLOOR_STEP = "Landing floor (make land-check BASE=…)"


def _jobs() -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    return loaded["jobs"]


def _step_at(job: dict[str, Any], name: str) -> tuple[int, dict[str, Any]]:
    for index, step in enumerate(job.get("steps") or []):
        if step.get("name") == name:
            return index, step
    raise AssertionError(f"job has no step named {name!r}")


def _flat(step: dict[str, Any]) -> str:
    return " ".join(str(step.get("run") or "").split())


def test_plan_job_owns_the_base_gates_and_shard_manifest() -> None:
    plan = _jobs()["plan"]
    _at, step = _step_at(plan, PLAN_STEP)
    body = _flat(step)
    assert 'scripts/land_floor.py --compare-base "$COMPARE_BASE" --pr-base "$PR_BASE"' in body
    assert (
        'scripts/verify_changed.py --base "$base" --ci-plan --plan-out .cache/tdt-ci/plan.json'
        in body
    )
    assert env_value(step, "EVENT_NAME") == "${{ github.event_name }}"
    assert env_value(step, "CI_SHARDS") == "${{ vars.CI_SHARDS }}"
    upload = next(s for s in plan["steps"] if s.get("name") == "Upload plan manifest")
    assert upload.get("if") == "always()" and upload["with"]["retention-days"] == 14
    assert ".cache/tdt-ci/plan.json" in str(upload["with"]["path"])


def env_value(step: dict[str, Any], key: str) -> Any:
    return (step.get("env") or {}).get(key)


def test_conditional_installs_and_witness_live_in_the_matrix_shard() -> None:
    job = _jobs()["backend-test"]
    assert job["needs"] == "plan"
    assert job["if"] == (
        "needs.plan.result == 'success' && needs.plan.outputs.needs_backend == 'true'"
        " && needs.plan.outputs.mode == 'selected'"
    )
    assert job["strategy"]["matrix"]["shard"] == "${{ fromJSON(needs.plan.outputs.shards) }}"
    _, npm = _step_at(job, FRONTEND_STEP)
    _, browser = _step_at(job, BROWSER_STEP)
    _, witness = _step_at(job, WITNESS_STEP)
    assert (
        npm.get("if")
        == browser.get("if")
        == witness.get("if")
        == "matrix.shard.needs_frontend == true"
    )
    assert env_value(witness, "NEEDS_FRONTEND") == "${{ matrix.shard.needs_frontend }}"
    assert "timeout 240 npm ci --no-audit --no-fund" in _flat(npm)
    assert "timeout 420 npx playwright install --with-deps chromium webkit" in _flat(browser)
    for step in (npm, browser):
        assert 'if [ "$status" -eq 124 ]' in _flat(step)
        assert 0 < step["timeout-minutes"] <= 10
        assert "continue-on-error" not in step and "|| true" not in _flat(step)
    assert "continue-on-error" not in witness
    assert "services" not in job
    for name in (
        "Start Postgres (DB shards)",
        "Create disposable test database",
        "Apply migrations to the disposable test database",
    ):
        _, db_step = _step_at(job, name)
        assert db_step.get("if") == "matrix.shard.needs_db == true", name
    _, rg_step = _step_at(job, "Install ripgrep")
    assert rg_step.get("if") == "matrix.shard.needs_rg == true"
    _, run = _step_at(job, "Run shard (observed)")
    body = _flat(run)
    assert "scripts/verify_shard.py --cap 140 --jobs 4" in body
    assert ".cache/tdt-shards/shard-$SHARD_INDEX.json" in body
    assert env_value(run, "BASE") == "${{ needs.plan.outputs.base }}"
    assert env_value(run, "SHARD_FILES") == "${{ join(matrix.shard.files, ' ') }}"


def test_fallback_and_checks_floor_keep_no_suite_in_the_checks_job() -> None:
    fallback = _jobs()["backend-fallback"]
    assert "mode == 'fallback'" in fallback["if"]
    _, witness = _step_at(fallback, WITNESS_STEP)
    assert witness.get("if") == "needs.plan.outputs.needs_frontend == 'true'"
    assert env_value(witness, "NEEDS_FRONTEND") == "${{ needs.plan.outputs.needs_frontend }}"
    _, run = _step_at(fallback, "Run whole-suite fallback (observed)")
    assert 'scripts/verify_changed.py --base "$BASE" --pr' in _flat(run)
    floor = _jobs()["backend-floor"]
    assert "services" not in floor
    steps = floor["steps"]
    assert not any(str(s.get("uses", "")).startswith("actions/setup-node@") for s in steps)
    _, floor_step = _step_at(floor, FLOOR_STEP)
    assert _flat(floor_step) == 'make land-check BASE="$BASE_SHA" ARGS=--without-owner-tests'
    assert not floor_step.get("continue-on-error")
    static_job = _jobs()["static"]
    _, static = _step_at(static_job, "Static stage (verify-changed)")
    assert "--static-only" in _flat(static)
    assert env_value(static, "BASE_SHA") == "${{ needs.plan.outputs.base }}"
    floor_text = VERIFY.read_text().split("  backend-floor:", 1)[1].split("  static:", 1)[0]
    assert "postgres:17" in floor_text
    assert "--static-only" not in floor_text
