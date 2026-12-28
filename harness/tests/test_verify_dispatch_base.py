"""Workflow_dispatch base wiring: the input feeds every compare-base consumer."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from harness.core import proc

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
SEAM = "Seam gate (executable check per touched seam, explicit base)"


def _workflow() -> dict:
    return yaml.safe_load(VERIFY.read_text(encoding="utf-8"))


def test_dispatch_base_input_populates_compare_base_for_floor_and_seam() -> None:
    workflow = _workflow()
    compare = str((workflow.get("env") or {}).get("COMPARE_BASE") or "")
    assert "github.event.inputs.base" in compare, compare
    assert "github.event_name == 'workflow_dispatch'" in compare, compare
    assert "github.event.pull_request.base.sha" in compare and "github.event.before" in compare
    plan = workflow["jobs"]["plan"]["steps"]
    assert sum('--compare-base "$COMPARE_BASE"' in str(s.get("run") or "") for s in plan) == 1
    floor_job = workflow["jobs"]["backend-floor"]
    assert "needs" not in floor_job, "the floor resolves the base itself in parallel with plan"
    floor = floor_job["steps"]
    assert sum('--compare-base "$COMPARE_BASE"' in str(s.get("run") or "") for s in floor) == 1
    base_step = next(s for s in floor if s.get("name") == "Start Postgres (integration-mode pins)")
    assert (base_step.get("env") or {}).get(
        "PR_BASE"
    ) == "${{ github.event.pull_request.base.sha }}"
    base_run = str(base_step.get("run") or "")
    assert 'scripts/land_floor.py --compare-base "$COMPARE_BASE" --pr-base "$PR_BASE"' in base_run
    assert 'echo "BASE_SHA=$base" >> "$GITHUB_ENV"' in base_run
    floor_step = next(s for s in floor if s.get("name") == "Landing floor (make land-check BASE=…)")
    assert "BASE_SHA" not in (floor_step.get("env") or {})
    seam = next(s for s in workflow["jobs"]["static"]["steps"] if s.get("name") == SEAM)
    assert (seam.get("env") or {}).get("SEAM_BASE") == "${{ env.COMPARE_BASE }}"
    suite = next(
        s
        for s in workflow["jobs"]["land-suite"]["steps"]
        if "make land-suite BASE=" in str(s.get("run") or "")
    )
    assert (suite.get("env") or {}).get("BASE") == "${{ github.event.inputs.base }}"


def test_empty_dispatch_base_is_refused_with_a_named_reason() -> None:
    ran = proc.run(
        (sys.executable, str(ROOT / "scripts" / "land_floor.py"), "--compare-base", ""),
        timeout=60,
    )
    assert ran.code == 2, (ran.code, ran.stdout, ran.stderr)
    assert "workflow_dispatch" in ran.stderr and "base" in ran.stderr, ran.stderr
