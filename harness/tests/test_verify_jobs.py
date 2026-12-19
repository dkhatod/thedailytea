"""The verify jobs' runner environment: `rg`, the frontend tree, the checked-out ref, the banner.

`test_verification_workflow.py` owns the gates the jobs run and sits at its 782-line budget;
these are the facts about the runner and the checked-out tree that made a green tree red in CI:

- `ubuntu-latest` ships no ripgrep, and `scripts/check_search_truth.py` shells `rg` directly:
  the six `scripts/tests/test_check_search_truth.py` cases refused with exit 127 in the
  `land-suite` job and in the backend job's `make land-check` owner-tests/fallback (both run
  `scripts/tests`);
- the backend job ran the landing floor before installing `node_modules`, so a frontend
  fallback (`make tests-fe`) would red on `Could not resolve 'vitest/config'` instead of on its
  own tests;
- GitHub checks out the PR merge commit, whose tree digest differs from the suite receipt the
  author committed the moment the base moves, so `tip-audit`'s `suite_green` check reds on every
  PR whose base moved: the backend floor tests the PR head instead (the receipt is valid), and
  `land-suite` re-earns the receipt on the pushed merge candidate;
- GNU Make 4.3 auto-enables `--print-directory` for sub-makes (MAKELEVEL > 0), so every `make` a
  test spawns inside a recipe prints `make[1]: Entering directory` — over `make help`'s line cap
  (`test_tool_inventory::test_first_minute`) and into `test_ops_verdicts`' empty-output assertion.
  One workflow-level `MAKEFLAGS: --no-print-directory` covers every step and every make it
  starts; `scripts/verify_stages.py::stage_env` sets the same flag for its stages
  (`scripts/tests/test_verify_stages.py`).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from harness.core import proc

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"

#: One line, the same apt invocation nightly's `guards` job already uses for `make selftest`.
RIPGREP_INSTALL = "sudo apt-get update -qq && sudo apt-get install -y -qq ripgrep"
FLOOR_STEP = "Landing floor (make land-check BASE=…)"
SEAM_STEP = "Seam gate (executable check per touched seam, explicit base)"
SHADOW_STEP = "Record selector shadow selection"
FRONTEND_STEP = "Install frontend tree (verify-changed's whole-suite fallback)"
SUITE_STEP = "Full suite and receipt (make land-suite)"


def _workflow() -> dict[str, Any]:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), "verify.yml is not a mapping"
    return loaded


def _job(name: str) -> dict[str, Any]:
    job = (_workflow().get("jobs") or {}).get(name)
    assert job, f"verify.yml has no {name} job"
    return job


def _step_at(job: dict[str, Any], name: str) -> tuple[int, dict[str, Any]]:
    for index, step in enumerate(job.get("steps") or []):
        if step.get("name") == name:
            return index, step
    raise AssertionError(f"{job.get('name') or 'job'} has no step named {name!r}")


def test_the_jobs_that_run_scripts_tests_install_ripgrep_before_them() -> None:
    jobs = _workflow()["jobs"]
    with_install = [
        name
        for name, spec in jobs.items()
        if any(step.get("name") == "Install ripgrep" for step in spec.get("steps") or [])
    ]
    assert with_install == ["backend", "land-suite"], (
        "the two jobs that run `scripts/tests` (and so scripts/check_search_truth.py's `rg`) are "
        f"the only ones that need the install, one line each: {with_install}"
    )
    for job_name, before_step in (("backend", FLOOR_STEP), ("land-suite", SUITE_STEP)):
        install_at, install = _step_at(jobs[job_name], "Install ripgrep")
        before_at, _ = _step_at(jobs[job_name], before_step)
        assert install.get("run") == RIPGREP_INSTALL, (
            f"{job_name}'s ripgrep install is not the one-line apt command: {install!r}"
        )
        assert install_at < before_at, (
            f"{job_name} installs ripgrep after {before_step!r}, so the step that shells `rg` "
            "still refuses"
        )


def test_the_backend_installs_the_frontend_tree_before_the_landing_floor() -> None:
    backend = _job("backend")
    npm_at, npm = _step_at(backend, FRONTEND_STEP)
    floor_at, _ = _step_at(backend, FLOOR_STEP)
    assert npm.get("working-directory") == "frontend", npm
    assert npm.get("run") == "npm ci --no-audit --no-fund", npm
    assert npm_at < floor_at, (
        "the floor runs verify-changed, whose frontend fallback calls `make tests-fe` → "
        "`npx vitest --run`; with node_modules installed after it, that fallback reds on "
        "`Could not resolve 'vitest/config'` instead of on its own tests"
    )


def test_the_backend_floor_tests_the_pull_request_head_not_the_merge_commit() -> None:
    backend_checkout = _job("backend")["steps"][0]
    with_ = backend_checkout.get("with") or {}
    assert with_.get("fetch-depth") == 0, with_
    assert with_.get("ref") == "${{ github.event.pull_request.head.sha || github.sha }}", (
        "the backend floor must check out the PR head sha (the author's committed tree, whose "
        "suite receipt stays valid) and fall back to github.sha on push events: "
        f"{with_.get('ref')!r}"
    )
    suite_checkout = _job("land-suite")["steps"][0]
    suite_with = suite_checkout.get("with") or {}
    assert "ref" not in suite_with, (
        "the land-suite job runs on the pushed merge candidate (push to land/**) and must check "
        f"out the pushed tip, not a PR ref: {suite_with.get('ref')!r}"
    )
    assert suite_with.get("fetch-depth") == 0, suite_with


def test_the_floor_step_derives_a_pull_requests_base_from_the_last_landed_floor() -> None:
    """A PR's land-check compares with the last landed floor, not `main`; seam keeps PR base.

    Owner ruling (18 Dec): PR #129 at 746ebe584 ran `make land-check` with base `db5085eb`
    (`main`) and failed on 8 389 unmarked comment(s) added since it -- comments across 713 commits
    that predate the why-marker rule -- while the land-77 receipt `8b4a44baa` is green. The seam
    gate and the visibility row ask what *this* diff changed and keep the PR base.
    """
    backend = _job("backend")
    _floor_at, floor = _step_at(backend, FLOOR_STEP)
    assert (floor.get("env") or {}).get("PR_BASE") == "${{ github.event.pull_request.base.sha }}", (
        "the floor step must hand the PR base to its one derivation owner as PR_BASE (empty on a "
        f"push run, where the base stays the push's `before` sha): {floor.get('env')!r}"
    )
    body = [line.strip() for line in str(floor.get("run") or "").splitlines() if line.strip()]
    assert body == [
        'base="$(uv run python scripts/land_floor.py '
        '--compare-base "$COMPARE_BASE" --pr-base "$PR_BASE")"',
        'make land-check BASE="$base"',
    ], f"the floor step must derive its base through scripts/land_floor.py: {body}"
    assert (ROOT / "scripts" / "land_floor.py").is_file(), (
        "the floor step names scripts/land_floor.py, which is the one owner of the derivation"
    )
    _seam_at, seam = _step_at(backend, SEAM_STEP)
    assert (seam.get("env") or {}).get("SEAM_BASE") == "${{ env.COMPARE_BASE }}", (
        "the seam gate keeps the workflow's COMPARE_BASE (the PR base): it asks what this diff "
        f"touched, not what landed since the last floor: {seam.get('env')!r}"
    )
    _shadow_at, shadow = _step_at(backend, SHADOW_STEP)
    assert "${{ github.event.pull_request.base.sha }}" in str(shadow.get("run") or ""), (
        "the selector shadow row keeps diffing against the PR base: its denominator is every "
        f"PR's diff, not the floor's delta: {shadow.get('run')!r}"
    )


def test_the_workflow_turns_off_the_make_directory_banner_for_every_step(tmp_path: Path) -> None:
    """GNU Make 4.3 prints `make[1]: Entering directory` for a sub-make under MAKELEVEL > 0.

    `make land-check` and `make land-suite` run on ubuntu-latest (GNU Make 4.3): the recipe hands
    MAKELEVEL=1 to pytest, and every `make` a test spawns (`make help` in `test_first_minute`,
    `make selftest` in `test_ops_verdicts`) then prints the banner. `--no-print-directory` is
    read from the child's environment (MAKEFLAGS), so one workflow-level env value covers both
    jobs and every step they run; the probe target, given only that env value, shows the flag
    reaching a recipe's children.
    """
    flags = (_workflow().get("env") or {}).get("MAKEFLAGS")
    assert flags == "--no-print-directory", (
        "verify.yml no longer sets MAKEFLAGS=--no-print-directory for its steps; on GNU Make 4.3 "
        f"the sub-makes the floor and land-suite tests spawn print the directory banner: {flags!r}"
    )
    probe = tmp_path / "probe.mk"
    probe.write_text("verify-jobs-probe:\n\t@echo MAKEFLAGS=$$MAKEFLAGS\n", encoding="utf-8")
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"MAKEFLAGS", "MFLAGS", "MAKELEVEL", "ARGS", "BASE", "LANE"}
    }
    env["MAKEFLAGS"] = str(flags)
    done = proc.run(
        ["make", "-f", "Makefile", "-f", str(probe), "verify-jobs-probe"],
        cwd=ROOT,
        env=env,
        timeout=60,
    )
    assert done.code == 0, (done.stdout, done.stderr)
    assert "--no-print-directory" in done.stdout, (
        "the workflow's MAKEFLAGS value does not reach a recipe's children, so on GNU Make 4.3 "
        f"the sub-makes tests spawn print the directory banner: {done.stdout.strip()!r}"
    )
