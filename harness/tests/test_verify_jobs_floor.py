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

import os
from pathlib import Path
from typing import Any

import yaml

from harness.core import proc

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


def test_plan_and_floor_resolve_the_same_base_through_one_owner() -> None:
    plan = _job("plan")
    _plan_at, plan_step = _step_at(plan, "Plan base, gates and shards")
    assert (plan_step.get("env") or {}).get(
        "PR_BASE"
    ) == "${{ github.event.pull_request.base.sha }}", (
        f"the plan step hands the PR base to its one derivation owner as PR_BASE: {plan_step!r}"
    )
    body = [line.strip() for line in str(plan_step.get("run") or "").splitlines() if line.strip()]
    assert body[0] == (
        'if [ "$EVENT_NAME" = "workflow_dispatch" ] && [ "$VERIFY_SELECTION" = "profile" ]; then'
    ), f"the plan step must derive its base through scripts/land_floor.py: {body}"
    assert (
        'base="$(python3 scripts/land_floor.py --compare-base "$COMPARE_BASE" '
        '--pr-base "$PR_BASE")"'
    ) in body, body
    assert (
        'python3 scripts/verify_changed.py --base "$base" --ci-plan '
        '--plan-out .cache/tdt-ci/plan.json >> "$GITHUB_OUTPUT"'
    ) in body, body
    assert (
        'base="$(uv run --no-project --python 3.13 python scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"'
    ) in body, body
    assert (
        'uv run --no-project --python 3.13 python scripts/verify_changed.py --base "$base" '
        '--ci-plan --plan-out .cache/tdt-ci/plan.json >> "$GITHUB_OUTPUT"'
    ) in body, body
    setup = next(
        step
        for step in plan["steps"]
        if str(step.get("uses", "")).startswith("astral-sh/setup-uv@")
    )
    assert setup.get("if") == (
        "github.event_name != 'workflow_dispatch' || github.event.inputs.selection != 'profile'"
    ), setup
    assert (setup.get("with") or {}).get("enable-cache") is False
    assert not any(str(step.get("name") or "") == "Install" for step in plan["steps"]), (
        "plan uses stdlib scripts only and must not pay uv sync"
    )
    assert not any("uv sync" in str(step.get("run") or "") for step in plan["steps"])
    assert "--no-project --python 3.13" in str(plan_step.get("run") or "")
    assert "--ci-plan --plan-out .cache/tdt-ci/plan.json" in " ".join(body), body
    assert (ROOT / "scripts" / "land_floor.py").is_file()
    floor = _job("backend-floor")
    assert "needs" not in floor, (
        "backend-floor starts in parallel with plan: a serial plan wait put 24 s plan + 8 s queue "
        "gap ahead of the 98 s floor in run 52303815519"
    )
    _pg_at, postgres = _step_at(floor, "Start Postgres (integration-mode pins)")
    assert (postgres.get("env") or {}).get(
        "PR_BASE"
    ) == "${{ github.event.pull_request.base.sha }}", postgres
    pg_body = [
        line.strip()
        for line in str(postgres.get("run") or "").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert pg_body[0] == (
        'base="$(python3 scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"'
    ), f"the floor resolves its base through the same owner script and inputs: {pg_body}"
    assert pg_body[1] == 'echo "BASE_SHA=$base" >> "$GITHUB_ENV"', pg_body
    _floor_at, floor_step = _step_at(floor, FLOOR_STEP)
    assert "BASE_SHA" not in (floor_step.get("env") or {}), (
        f"the floor step reads BASE_SHA from GITHUB_ENV, not the plan output: {floor_step!r}"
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
    assert "services" not in floor
    _at, postgres = _step_at(floor, "Start Postgres (integration-mode pins)")
    assert postgres.get("timeout-minutes") == 3
    assert (postgres.get("env") or {}).get("PR_BASE") == "${{ github.event.pull_request.base.sha }}"
    run = str(postgres.get("run") or "")
    assert 'base="$(python3 scripts/land_floor.py ' in run
    assert 'echo "BASE_SHA=$base" >> "$GITHUB_ENV"' in run
    assert "derive_gate.pull_request_source" in run
    assert "docker run -d --name tdt-postgres" in run
    assert "-p 5432:5432 postgres:17" in run
    assert "--tmpfs /var/lib/postgresql/data:rw,size=512m" in run
    assert "--no-sync" in run
    assert "fsync=off" in run
    assert "synchronous_commit=off" in run
    assert "full_page_writes=off" in run
    assert "pg_isready -h 127.0.0.1 -U dailytea -d dailytea" in run
    assert "sleep 0.25" in run
    assert run.index("derive_gate.pull_request_source") < run.index("docker run")
    assert run.index("docker run") < run.index("docker logs tdt-postgres")


def test_the_floor_postgres_step_skips_source_mode_and_starts_docker_for_integration(
    tmp_path: Path,
) -> None:
    _at, step = _step_at(_job("backend-floor"), "Start Postgres (integration-mode pins)")
    run = str(step.get("run") or "")
    calls = tmp_path / "calls"
    uv_body = """#!/bin/sh
printf 'uv %s\n' "$*" >> "$CALLS"
exit "${UV_RC:-0}"
"""
    docker_body = """#!/bin/sh
printf 'docker %s\n' "$*" >> "$CALLS"
exit 0
"""
    for name, body in (("uv", uv_body), ("docker", docker_body)):
        stub = tmp_path / name
        stub.write_text(body)
        stub.chmod(0o755)
    github_env = tmp_path / "github_env"
    base_env = os.environ | {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "CALLS": str(calls),
        "COMPARE_BASE": "compare-base-sha",
        "PR_BASE": "pr-base-sha",
        "GITHUB_ENV": str(github_env),
    }
    source = proc.run(
        ["bash", "-euo", "pipefail", "-c", run],
        cwd=ROOT,
        env=base_env | {"UV_RC": "0"},
        timeout=30,
    )
    assert source.code == 0, source.stderr
    assert github_env.read_text() == "BASE_SHA=pr-base-sha\n"
    source_calls = calls.read_text().splitlines()
    assert any(line.startswith("uv ") for line in source_calls), source_calls
    assert not any(line.startswith("docker ") for line in source_calls)
    calls.unlink()
    github_env.write_text("")
    integration = proc.run(
        ["bash", "-euo", "pipefail", "-c", run],
        cwd=ROOT,
        env=base_env | {"UV_RC": "1"},
        timeout=30,
    )
    assert integration.code == 0, integration.stderr
    integration_calls = calls.read_text().splitlines()
    assert any("docker run -d --name tdt-postgres" in line for line in integration_calls)
    assert any("postgres:17" in line for line in integration_calls)
    assert any(
        "--tmpfs /var/lib/postgresql/data:rw,size=512m" in line for line in integration_calls
    )
    assert any("--no-sync" in line for line in integration_calls)
    assert any("fsync=off" in line for line in integration_calls)
    assert any("docker exec tdt-postgres pg_isready" in line for line in integration_calls)


def test_floor_pulls_postgres_before_checkout_for_non_pr_events() -> None:
    floor = _job("backend-floor")
    names = [str(step.get("name") or "") for step in floor["steps"]]
    pre = floor["steps"][0]
    assert pre.get("name") == "Pull Postgres image (integration mode)"
    assert pre.get("if") == "github.event_name != 'pull_request'"
    run = str(pre.get("run") or "")
    for token in ("nohup sh -c 'docker pull postgres:17'", "tdt-postgres-pull.log"):
        assert token in run, token
    checkout_at = next(
        index
        for index, step in enumerate(floor["steps"])
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )
    resolve_at = names.index("Start Postgres (integration-mode pins)")
    assert names.index("Pull Postgres image (integration mode)") < checkout_at < resolve_at
    resolve = str(_step_at(floor, "Start Postgres (integration-mode pins)")[1].get("run") or "")
    assert "docker run -d --name tdt-postgres" in resolve
    assert "tdt-postgres-pull.log" in resolve
