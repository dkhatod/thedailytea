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
- the backend floor tests the PR head rather than GitHub's merge commit; `land-suite` is an
  optional/manual truth job (`workflow_dispatch` only) and never runs on push or pull request;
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
RIPGREP_INSTALL = (
    'url="https://github.com/BurntSushi/ripgrep/releases/download/14.1.1/'
    'ripgrep-14.1.1-x86_64-unknown-linux-musl.tar.gz"\n'
    'curl -fsSL --retry 2 --max-time 60 "$url" -o /tmp/rg.tar.gz\n'
    'echo "4cf9f2741e6c465ffdb7c26f38056a59e2a2544b51f7cc128ef28337eeae4d8e  '
    '/tmp/rg.tar.gz" | sha256sum -c -\n'
    "tar -xzf /tmp/rg.tar.gz -C /tmp\n"
    "sudo install -m 0755 /tmp/ripgrep-14.1.1-x86_64-unknown-linux-musl/rg "
    "/usr/local/bin/rg\n"
    "rg --version\n"
)
FLOOR_STEP = "Landing floor (make land-check BASE=…)"
FRONTEND_STEP = "Install frontend tree (verify-changed frontend/fallback selection)"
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
    assert with_install == ["backend-test", "backend-fallback", "land-suite"], (
        "the jobs that run pytest/scripts tests (and so scripts/check_search_truth.py's `rg`) are "
        f"the only ones that need the install, one line each: {with_install}"
    )
    for job_name, before_step in (
        ("backend-test", "Run shard (observed)"),
        ("backend-fallback", "Run whole-suite fallback (observed)"),
        ("land-suite", SUITE_STEP),
    ):
        install_at, install = _step_at(jobs[job_name], "Install ripgrep")
        before_at, _ = _step_at(jobs[job_name], before_step)
        assert install.get("run") == RIPGREP_INSTALL, (
            f"{job_name}'s ripgrep install is not the pinned checksummed binary: {install!r}"
        )
        assert "apt-get" not in str(install.get("run"))
        assert install_at < before_at, (
            f"{job_name} installs ripgrep after {before_step!r}, so the step that shells `rg` "
            "still refuses"
        )


def test_the_backend_installs_the_frontend_tree_before_the_selected_run() -> None:
    for job_name, run_step in (
        ("backend-test", "Run shard (observed)"),
        ("backend-fallback", "Run whole-suite fallback (observed)"),
    ):
        backend = _job(job_name)
        npm_at, npm = _step_at(backend, FRONTEND_STEP)
        run_at, _ = _step_at(backend, run_step)
        assert npm.get("working-directory") == "frontend", npm
        assert "npm ci --no-audit --no-fund" in str(npm.get("run")), npm
        assert npm_at < run_at, (
            f"{job_name} runs verify-changed's frontend fallback/selected tests; node_modules "
            "must be installed before the run"
        )
    floor = _job("backend-floor")
    assert FRONTEND_STEP not in [str(step.get("name") or "") for step in floor["steps"]]


def test_the_backend_floor_tests_the_pull_request_head_not_the_merge_commit() -> None:
    backend_checkout = next(
        step
        for step in _job("backend-floor")["steps"]
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )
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
