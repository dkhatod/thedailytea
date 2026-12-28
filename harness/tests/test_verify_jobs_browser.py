"""The jobs that launch Playwright from frontend/node_modules install their browsers first.

The backend job's `make tests-fe` fallback — the no-FILES floor and any selected `.e2e.ts` —
runs Playwright and is reachable from `make land-check`'s owner-tests. It needs Chromium and
WebKit because `frontend/src/routes/archive/archive.e2e.ts` launches both engines itself; without
Chromium PR #129's backend job installed node_modules and still exited 2 (`Executable doesn't
exist`, 362 s), and Chromium-only reds archive's two WebKit cases on PR #142. The land-suite job
runs `scripts/edition_reel/tests`, whose page shots launch Chromium from that same tree. The e2e
job owns the smoke install command.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
CHROMIUM_STEP = "Install Chromium and WebKit (verify-changed tests-fe/fallback selection)"
LAND_SUITE_CHROMIUM_STEP = "Install Chromium (edition_reel shots)"
CHROMIUM_INSTALL = "npx playwright install chromium"
BACKEND_BROWSER_INSTALL = "npx playwright install --with-deps chromium webkit"
E2E_STEP = "Install Chromium"
FLOOR_STEP = "Landing floor (make land-check BASE=…)"
FRONTEND_STEP = "Install frontend tree (harness/tests vitest cases)"
SUITE_STEP = "Full suite and receipt (make land-suite)"


def _step_at(job: dict[str, Any], name: str) -> tuple[int, dict[str, Any]]:
    for index, step in enumerate(job.get("steps") or []):
        if step.get("name") == name:
            return index, step
    raise AssertionError(f"job has no step named {name!r}")


def test_the_backend_installs_chromium_before_the_landing_floor() -> None:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    jobs: dict[str, Any] = loaded["jobs"]
    with_browser = [
        name
        for name, spec in jobs.items()
        if any(step.get("name") == CHROMIUM_STEP for step in spec.get("steps") or [])
    ]
    assert with_browser == ["backend-test", "backend-fallback"], (
        "the jobs that run verify-changed's `make tests-fe` fallback/selected tests install "
        f"browsers; the e2e job has its own install step: {with_browser}"
    )
    for job_name, run_step in (
        ("backend-test", "Run shard (observed)"),
        ("backend-fallback", "Run whole-suite fallback (observed)"),
    ):
        chromium_at, chromium = _step_at(jobs[job_name], CHROMIUM_STEP)
        run_at, _ = _step_at(jobs[job_name], run_step)
        assert chromium.get("working-directory") == "frontend", chromium
        assert BACKEND_BROWSER_INSTALL in str(chromium.get("run")), chromium
        assert chromium_at < run_at, (
            f"Browsers are installed after the run that needs them: {job_name}"
        )
    _, e2e_install = _step_at(jobs["e2e"], E2E_STEP)
    assert e2e_install.get("run") == CHROMIUM_INSTALL, (
        f"the e2e job's Chromium install command changed: {e2e_install!r}"
    )
    assert jobs["e2e"]["timeout-minutes"] >= 25, (
        "a slow apt mirror cancelled run 51030142069 at 15 min during the Chromium install"
    )


def test_chromium_only_installs_skip_apt_system_dependencies() -> None:
    for workflow in ("verify.yml", "nightly.yml"):
        loaded = yaml.safe_load(
            (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
        )
        for job_name, job in loaded["jobs"].items():
            for step in job.get("steps") or []:
                run = str(step.get("run") or "")
                if "playwright install" not in run:
                    continue
                if "webkit" in run:
                    assert "--with-deps" in run, (workflow, job_name, step.get("name"))
                else:
                    assert "--with-deps" not in run, (workflow, job_name, step.get("name"))


def test_the_land_suite_job_installs_chromium_before_the_suite() -> None:
    loaded = yaml.safe_load(VERIFY.read_text(encoding="utf-8"))
    job: dict[str, Any] = loaded["jobs"]["land-suite"]
    frontend_at, frontend = _step_at(job, FRONTEND_STEP)
    chromium_at, chromium = _step_at(job, LAND_SUITE_CHROMIUM_STEP)
    suite_at, _ = _step_at(job, SUITE_STEP)
    assert frontend.get("working-directory") == "frontend", frontend
    assert chromium.get("working-directory") == "frontend", chromium
    assert chromium.get("run") == CHROMIUM_INSTALL, chromium
    assert frontend_at < chromium_at < suite_at, (
        "land-suite must install Chromium after frontend/node_modules and before the suite that "
        f"runs scripts/edition_reel/tests: {frontend_at}, {chromium_at}, {suite_at}"
    )
