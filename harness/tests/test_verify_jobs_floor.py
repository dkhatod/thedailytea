"""A landing floor uses the PR base on pull requests and the bounded push before sha on pushes.

Owner ruling (21 Dec, fixing PR #142): a pull-request floor diffs the PR's own base
(`github.event.pull_request.base.sha`), never a landed receipt from its ancestry: PR #142 was based
on `856180c` but CI selected the older `8d4259bc` receipt and owner-tests selected too much of
history. A push keeps its `before` sha as the same bounded base; a landed land-suite receipt
replaces it only when the receipt is at or after that before sha, and an unknown before sha refuses
exit 2. The floor step hands its base to one owner (`scripts/land_floor.py`); the seam gate
and the selector shadow row also keep the PR base, because they ask what *this* diff changed. The
derivation itself is proved on real git fixtures in `scripts/tests/test_land_floor.py`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
FLOOR_STEP = "Landing floor (make land-check BASE=…)"
SEAM_STEP = "Seam gate (executable check per touched seam, explicit base)"
SHADOW_STEP = "Record selector shadow selection"


def _job(name: str) -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    job: dict[str, Any] = loaded["jobs"][name]
    return job


def _step_at(job: dict[str, Any], name: str) -> tuple[int, dict[str, Any]]:
    for index, step in enumerate(job.get("steps") or []):
        if step.get("name") == name:
            return index, step
    raise AssertionError(f"job has no step named {name!r}")


def test_the_plan_derives_the_base_and_the_checks_floor_consumes_it() -> None:
    plan = _job("plan")
    _plan_at, plan_step = _step_at(plan, "Plan base, gates and shards")
    assert (plan_step.get("env") or {}).get(
        "PR_BASE"
    ) == "${{ github.event.pull_request.base.sha }}", (
        f"the plan step hands the PR base to its one derivation owner as PR_BASE: {plan_step!r}"
    )
    body = [line.strip() for line in str(plan_step.get("run") or "").splitlines() if line.strip()]
    assert body[0] == (
        'base="$(uv run python scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"'
    ), f"the plan step must derive its base through scripts/land_floor.py: {body}"
    assert "--ci-plan --plan-out .cache/tdt-ci/plan.json" in " ".join(body), body
    assert (ROOT / "scripts" / "land_floor.py").is_file()
    floor = _job("backend-floor")
    _floor_at, floor_step = _step_at(floor, FLOOR_STEP)
    assert (floor_step.get("env") or {}).get("BASE_SHA") == "${{ needs.plan.outputs.base }}", (
        f"the checks floor consumes the plan's base: {floor_step!r}"
    )
    floor_body = [
        line.strip() for line in str(floor_step.get("run") or "").splitlines() if line.strip()
    ]
    assert floor_body == ['make land-check BASE="$BASE_SHA" ARGS=--without-owner-tests'], floor_body
    _seam_at, seam = _step_at(_job("static"), SEAM_STEP)
    assert (seam.get("env") or {}).get("SEAM_BASE") == "${{ env.COMPARE_BASE }}", (
        "the seam gate keeps the workflow's COMPARE_BASE (the PR base): it asks what this diff "
        f"touched, not what landed since the last floor: {seam.get('env')!r}"
    )
    _shadow_at, shadow = _step_at(_job("telemetry"), SHADOW_STEP)
    assert "${{ github.event.pull_request.base.sha }}" in str(shadow.get("run") or ""), (
        "the selector shadow row keeps diffing against the PR base: its denominator is every "
        f"PR's diff, not the floor's delta: {shadow.get('run')!r}"
    )


def test_the_seam_gate_skips_only_the_zero_before_new_branch_push() -> None:
    """A zero `before` is GitHub's new-branch push; every other base still reaches the gate."""
    _seam_at, seam = _step_at(_job("static"), SEAM_STEP)
    assert (seam.get("env") or {}).get("SEAM_BASE") == "${{ env.COMPARE_BASE }}"
    body = [line.strip() for line in str(seam.get("run") or "").splitlines() if line.strip()]
    zero = "0" * 40
    assert body == [
        f'if [ "$GITHUB_EVENT_NAME" = "push" ] && [ "$SEAM_BASE" = "{zero}" ]; then',
        'echo "seam gate: skipped on new-branch push (github.event.before is all zeros); '
        'the pull_request run gates this diff against the PR base"',
        "exit 0",
        "fi",
        'uv run harness/bin/harness.py check --fail-on-seam --base "$SEAM_BASE"',
    ], (
        "the seam gate skips only a push whose before is all zeros, with a message naming the "
        "pull_request gate; every other base reaches the harness explicit-base check: "
        f"{body!r}"
    )


def test_the_checks_floor_keeps_postgres_for_integration_mode_pins() -> None:
    floor = _job("backend-floor")
    postgres = (floor.get("services") or {}).get("postgres") or {}
    assert postgres.get("image") == "postgres:17", (
        "backend-floor runs integration-mode land-check for wave/derived PRs; its pins stage "
        f"migrates a disposable schema-doc database on the configured server: {floor!r}"
    )
    assert postgres.get("ports") == ["5432:5432"], postgres
    assert "pg_isready -U dailytea -d dailytea" in str(postgres.get("options") or ""), postgres
