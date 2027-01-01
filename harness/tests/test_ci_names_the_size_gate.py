"""CI must call the floor verb, not re-spell its own check list — and the floor owns the size gate.

Two drifts this guards, both measured. `verify.yml`'s "verify-fast, Python half" step used to
spell out ruff, pyrefly, lint-imports and pytest while `scripts/check_sizes.py` — the whole-tree
size gate — had no caller in any workflow: three files drifted over budget while every pull
request was green. And the floor (`make land-check`) landed with its own stages (owner tests by
the diff, parity trio, `check_sizes --changed`, static delta, pins re-derived, `tip-audit`) that no
workflow ran. So the workflow is parsed here rather than trusted: it must call the floor verb with
a base computed the way the repo's other steps compute one, it must not spell the static commands
again (each is a stage of the floor now), and the merge candidate (push to `land/**`) runs the
floor's full suite.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
MAKEFILE = ROOT / "Makefile"
LAND_CHECK = ROOT / "scripts" / "land_check.py"
VERDICT_SOURCES = ROOT / "scripts" / "verdict_sources.py"
#: The floor verb, exactly as the Makefile defines the target. A paraphrase here would let the
#: workflow call something else — or the same script with a flag that weakens it — and still pass.
FLOOR_VERB = "make land-check"
SUITE_VERB = "make land-suite"
#: The static list the workflow used to spell. None of these may appear in an executed CI line
#: again: the scoped linters are `verify_changed`'s static stage, the size gate is the floor's
#: `sizes` stage (`--changed`), and the wall certificate check is its `tip-audit` stage.
RESPELLED = (
    "uv run ruff check",
    "uv run pyrefly check",
    "scripts/check_sizes.py",
    "scripts/tip_audit.py",
)
#: The one static check the floor does not own, so its CI caller stays: the floor's stages are
#: ruff/format/pyrefly (scoped) plus the delta and sizes, not import-linter.
CI_ONLY_STATIC = "uv run lint-imports"


def _workflow() -> dict[str, Any]:
    return yaml.safe_load(VERIFY.read_text(encoding="utf-8"))


def _executed(step: dict[str, Any]) -> list[str]:
    """The step's `run` lines that are commands: a commented-out gate is not a caller."""
    body = step.get("run") or ""
    if not isinstance(body, str):
        return []
    return [
        line.strip()
        for line in body.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def _steps_running(fragment: str) -> list[tuple[str, dict[str, Any]]]:
    found: list[tuple[str, dict[str, Any]]] = []
    for job, spec in (_workflow().get("jobs") or {}).items():
        for step in spec.get("steps") or []:
            if any(fragment in line for line in _executed(step)):
                found.append((job, step))
    return found


def test_a_ci_step_calls_the_floor_verb_with_the_pr_base_on_pull_requests() -> None:
    workflow = _workflow()
    hits = _steps_running(FLOOR_VERB)
    assert len(hits) == 1, f"verify.yml calls {FLOOR_VERB!r} on {len(hits)} steps, not one: {hits}"
    job, step = hits[0]
    assert job == "backend-floor", f"floor job is backend-floor (checks-only), not {job}"
    lines = [line for line in _executed(step) if FLOOR_VERB in line]
    assert lines == [f'{FLOOR_VERB} BASE="$BASE_SHA" ARGS=--without-owner-tests'], (
        "the checks floor runs through the bare verb on the plan base variable, without owner "
        f"tests (they moved to the shard matrix), not a re-spelled check list: {lines}"
    )
    assert "BASE_SHA" not in (step.get("env") or {}), step
    floor = _workflow()["jobs"]["backend-floor"]
    assert "needs" not in floor, "the floor starts in parallel with plan, not after it"
    floor_pg = next(
        s for s in floor["steps"] if s.get("name") == "Start Postgres (integration-mode pins)"
    )
    floor_pg_run = _executed(floor_pg)
    assert floor_pg_run[0] == (
        'base="$(python3 scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"'
    ), f"the floor derives its base through the one owner script: {floor_pg_run}"
    assert floor_pg_run[1] == 'echo "BASE_SHA=$base" >> "$GITHUB_ENV"', floor_pg_run
    assert (floor_pg.get("env") or {}).get("PR_BASE") == "${{ github.event.pull_request.base.sha }}"
    plan_step = next(
        s
        for s in _workflow()["jobs"]["plan"]["steps"]
        if s.get("name") == "Plan base, gates and shards"
    )
    plan_lines = _executed(plan_step)
    assert plan_lines[0] == (
        'if [ "$EVENT_NAME" = "workflow_dispatch" ] && [ "$VERIFY_SELECTION" = "profile" ]; then'
    ), plan_lines
    assert plan_lines[1] == (
        'base="$(python3 scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"'
    ), plan_lines
    assert (
        'base="$(uv run --no-project --python 3.13 python scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"'
    ) in plan_lines, (
        "the plan's base is derived by its one owner, scripts/land_floor.py (the PR base on "
        f"pull requests, the bounded push before sha on pushes): {plan_lines}"
    )
    assert (plan_step.get("env") or {}).get(
        "PR_BASE"
    ) == "${{ github.event.pull_request.base.sha }}"
    assert not step.get("continue-on-error"), "a red floor must fail the job"
    compare = str((workflow.get("env") or {}).get("COMPARE_BASE") or "")
    assert "github.event.pull_request.base.sha" in compare and "github.event.before" in compare, (
        "COMPARE_BASE must be the seam gate's expression: the PR base sha for pull requests, "
        f"the push's `before` sha for pushes — got {compare!r}"
    )
    seam = [s for _, s in _steps_running("check --fail-on-seam")]
    assert seam and "COMPARE_BASE" in str(seam[0].get("env")), (
        "the seam gate keeps the workflow's own COMPARE_BASE expression (the PR base): it asks "
        "what *this* diff changed, not what landed since the last floor"
    )
    backend_checkout = next(
        step
        for step in _workflow()["jobs"]["backend-floor"]["steps"]
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )
    assert backend_checkout.get("with", {}).get("fetch-depth") == 0, (
        "the floor's BASE must exist in the checkout: fetch-depth: 0"
    )


def test_the_workflow_does_not_respell_the_floors_check_list() -> None:
    lines = [
        line
        for job, spec in (_workflow().get("jobs") or {}).items()
        for step in spec.get("steps") or []
        for line in _executed(step)
    ]
    repeated = [(cmd, line) for line in lines for cmd in RESPELLED if cmd in line]
    assert not repeated, (
        "verify.yml spells a static check the floor already owns; the floor verb is the one "
        f"owner (make land-check): {repeated}"
    )


def test_the_floor_recipe_and_its_sizes_stage_are_where_the_workflow_points() -> None:
    recipe = MAKEFILE.read_text(encoding="utf-8")
    assert 'uv run python scripts/land_check.py --base "$$base"' in recipe, (
        "the Makefile's land-check target no longer runs scripts/land_check.py with a resolved base"
    )
    assert "uv run python scripts/static_changed.py --print-base $(CALLER_BASE_ARG)" in recipe, (
        "the local land-check must resolve its PR base (claim / upstream merge-base) when bare"
    )
    floor = LAND_CHECK.read_text(encoding="utf-8")
    sources = VERDICT_SOURCES.read_text(encoding="utf-8")
    assert "sizes_argv(base)" in floor, (
        "the floor's sizes stage no longer calls verdict_sources.sizes_argv: the size gate would "
        "have no CI caller again"
    )
    assert "def sizes_argv(" in sources and '"--changed", base' in sources, (
        "verdict_sources.sizes_argv no longer passes --changed: the size gate would have no CI "
        "caller again"
    )


def test_land_suite_is_manual_optional_truth_only_and_uploads_a_receipt() -> None:
    workflow = _workflow()
    job = (workflow.get("jobs") or {}).get("land-suite")
    assert job, "verify.yml has no optional land-suite truth job"
    condition = str(job.get("if") or "")
    assert condition.strip() == "github.event_name == 'workflow_dispatch'", (
        "land-suite is manual workflow_dispatch truth only, never push/PR and never a landing "
        f"gate: {condition!r}"
    )
    assert "push" not in condition and "pull_request" not in condition, condition
    dispatch = next(v for k, v in workflow.items() if k in (True, "on"))["workflow_dispatch"]
    base_input = (dispatch or {}).get("inputs", {}).get("base") or {}
    assert base_input.get("required") is False and base_input.get("default") == "", base_input
    suite_steps = [
        step
        for step in job.get("steps") or []
        if any(line == SUITE_VERB or line.startswith(f"{SUITE_VERB} ") for line in _executed(step))
    ]
    assert len(suite_steps) == 1 and _executed(suite_steps[0]) == [f'{SUITE_VERB} BASE="$BASE"'], (
        f"land-suite must forward the one explicit base through `{SUITE_VERB}`: {suite_steps}"
    )
    assert suite_steps[0]["env"]["BASE"] == "${{ github.event.inputs.base }}", suite_steps[0]
    assert not suite_steps[0].get("continue-on-error"), "a red suite must fail the job"
    join_steps = [
        step
        for step in job.get("steps") or []
        if any("scripts/escape_rate.py" in line for line in _executed(step))
    ]
    assert len(join_steps) == 1, f"land-suite must execute the one escape-rate CLI: {join_steps}"
    assert "always()" in str(join_steps[0].get("if") or ""), join_steps[0]
    assert join_steps[0].get("continue-on-error") is True, (
        "the escape-rate report is a SETUP step: it must never gate the suite "
        "(scripts/explain_setup_prerequisites.py)"
    )
    suite_index = job["steps"].index(suite_steps[0])
    join_index = job["steps"].index(join_steps[0])
    assert suite_index < join_index, (suite_index, join_index)
    assert job["steps"][0].get("with", {}).get("fetch-depth") == 0, (
        "scripts/tests proves cited shas are commits (`test_explain`): a shallow checkout fails it"
    )
    uploads = [
        step
        for step in job.get("steps") or []
        if "suite_green.json" in str(step.get("with", {}).get("path") or "")
    ]
    assert uploads, "the job writes the receipt but uploads nothing: the receipt leaves no trace"
    paths = str(uploads[0].get("with", {}).get("path") or "")
    assert ".cache/tdt-visibility/visibility.duckdb" in paths, paths
    assert ".cache/land/escape-rate.txt" in paths, paths
    assert "always()" in str(uploads[0].get("if") or ""), uploads[0]


def test_import_linter_keeps_a_ci_caller_because_the_floor_does_not_own_it() -> None:
    hits = _steps_running(CI_ONLY_STATIC)
    assert len(hits) == 1, f"import-linter runs in {len(hits)} CI steps, not one: {hits}"
    job, step = hits[0]
    assert job == "static", job
    assert _executed(step) == [CI_ONLY_STATIC], _executed(step)
    assert not step.get("continue-on-error"), "a broken layering contract must fail the job"
