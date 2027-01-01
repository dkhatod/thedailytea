"""The plan job computes gates and shard matrix; installs stay conditional on the selected shard."""

from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402
from tools.test_visibility import ci_plan  # noqa: E402

PLAN_STEP = "Plan base, gates and shards"
FRONTEND_STEP = "Install frontend tree (verify-changed frontend/fallback selection)"
CACHE_STEP = "Cache Playwright Chromium (shard)"
BROWSER_STEP = "Install Chromium (verify-changed shard selection)"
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
    _, cache = _step_at(job, CACHE_STEP)
    _, browser = _step_at(job, BROWSER_STEP)
    _, witness = _step_at(job, WITNESS_STEP)
    assert (
        npm.get("if")
        == cache.get("if")
        == browser.get("if")
        == witness.get("if")
        == "matrix.shard.needs_frontend == true"
    )
    assert cache.get("uses") == "actions/cache@0057852bfaa89a56745cba8c7296529d2fc39830"
    assert str(cache.get("with", {}).get("key", "")).startswith(
        "playwright-${{ runner.os }}-chromium-"
    )
    assert env_value(witness, "NEEDS_FRONTEND") == "${{ matrix.shard.needs_frontend }}"
    assert "--names chromium" in _flat(witness)
    assert "timeout 240 npm ci --no-audit --no-fund" in _flat(npm)
    assert "timeout 420 npx playwright install chromium" in _flat(browser)
    assert "--with-deps" not in _flat(browser) and "webkit" not in _flat(browser)
    for step in (npm, browser):
        assert 'if [ "$status" -eq 124 ]' in _flat(step)
        assert 0 < step["timeout-minutes"] <= 10
        assert "continue-on-error" not in step and "|| true" not in _flat(step)
    assert "continue-on-error" not in witness
    assert "services" not in job
    for name in (
        "Pull Postgres image (DB shards)",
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
    assert "scripts/verify_shard.py --cap 210 --jobs 4" in body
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


def _selection() -> Selection:
    return Selection(
        base="HEAD",
        changed=("backend/app/core/x.py",),
        tests=("backend/tests/test_x.py",),
        universe=10,
        importers=1,
        rule="imports",
    )


def _no_fe() -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def test_profile_selection_owner_constructs_found_without_impact_selection() -> None:
    found = ci_plan.profile_found("base-sha")
    assert found.base == "base-sha"
    assert found.rule == "profile"
    assert found.tests == ci_plan.profile_selection()
    assert found.fallback == ""


def test_non_pr_ci_plan_does_not_run_diff_changed_paths(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("VERIFY_SELECTION", "")
    monkeypatch.setattr(
        "tools.test_visibility.obligations.changed_paths",
        lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("non-PR diff must not run")),
    )
    stream = io.StringIO()
    code = ci_plan.run_ci_plan(
        _selection(),
        _no_fe(),
        verify_changed.route,
        base="some-base",
        plan_out=tmp_path / "plan.json",
        out=stream,
    )
    assert code == 0
    assert "diff unavailable" not in capsys.readouterr().err
