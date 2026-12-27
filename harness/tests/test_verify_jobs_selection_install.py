"""Backend CI computes verify-changed's selection plan before conditional frontend/browser installs.

A fresh PR spent 1,054 s installing an unused frontend tree and Chromium/WebKit before a 54 s
red floor; 0/38 verify runs used the tests-fe fallback. The plan is computed first and gates
both installs, with bounded deadlines and a fail-closed install witness when selected. When the
plan selects frontend/fallback, the same floor still runs verify-changed's make tests-fe path.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
PLAN_STEP = "Compute verify-changed selection plan"
FRONTEND_STEP = "Install frontend tree (verify-changed frontend/fallback selection)"
BROWSER_STEP = "Install Chromium and WebKit (verify-changed tests-fe/fallback selection)"
WITNESS_STEP = "Verify verify-changed selection install witness"
FLOOR_STEP = "Landing floor (make land-check BASE=…)"


def _job() -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    return loaded["jobs"]["backend-floor"]


def _step_at(job: dict[str, Any], name: str) -> tuple[int, dict[str, Any]]:
    for index, step in enumerate(job.get("steps") or []):
        if step.get("name") == name:
            return index, step
    raise AssertionError(f"backend-floor has no step named {name!r}")


def _flat(step: dict[str, Any]) -> str:
    return " ".join(str(step.get("run") or "").split())


def test_backend_computes_the_selection_plan_first_and_gates_both_installs_on_it() -> None:
    backend = _job()
    plan_at, plan = _step_at(backend, PLAN_STEP)
    npm_at, npm = _step_at(backend, FRONTEND_STEP)
    browser_at, browser = _step_at(backend, BROWSER_STEP)
    witness_at, witness = _step_at(backend, WITNESS_STEP)
    floor_at, floor = _step_at(backend, FLOOR_STEP)
    assert plan.get("id") == "verify_selection", plan
    plan_body = _flat(plan)
    assert 'scripts/land_floor.py --compare-base "$COMPARE_BASE" --pr-base "$PR_BASE"' in plan_body
    assert 'scripts/verify_changed.py --base "$base" --ci-plan' in plan_body
    assert '>> "$GITHUB_OUTPUT"' in plan_body
    condition = "steps.verify_selection.outputs.needs_frontend == 'true'"
    assert npm.get("if") == condition, npm
    assert browser.get("if") == condition, browser
    assert npm.get("working-directory") == "frontend", npm
    assert browser.get("working-directory") == "frontend", browser
    assert plan_at < npm_at < browser_at < witness_at < floor_at, (
        plan_at,
        npm_at,
        browser_at,
        witness_at,
        floor_at,
    )
    assert "timeout 240 npm ci --no-audit --no-fund" in _flat(npm), npm
    assert "timeout 420 npx playwright install --with-deps chromium webkit" in _flat(browser), (
        browser
    )
    for step in (npm, browser):
        assert 'if [ "$status" -eq 124 ]' in _flat(step), step
        assert "timeout-minutes" in step and 0 < step["timeout-minutes"] <= 10, step
        assert "continue-on-error" not in step
        assert "|| true" not in _flat(step)
    assert "continue-on-error" not in witness
    env = witness.get("env") or {}
    assert env.get("NEEDS_FRONTEND") == "${{ steps.verify_selection.outputs.needs_frontend }}", env
    assert '-m tools.test_visibility.install_plan witness --needs "$NEEDS_FRONTEND"' in _flat(
        witness
    )
    assert floor.get("continue-on-error") is None, floor
    assert "make land-check BASE=" in _flat(floor)
