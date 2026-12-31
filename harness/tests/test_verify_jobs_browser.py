"""The jobs that launch Playwright from frontend/node_modules install their browsers first.

The selected shard matrix runs Python tests only: edition_reel shots launch Chromium and the
vitest e2e cases need Node, so shards install cached Chromium without `--with-deps` (no apt
mirror, no WebKit). The fallback runs verify-changed's `make tests-fe` and installs Chromium
always, adding `--with-deps webkit` only when the plan says the selected archive e2e file
launches both engines itself (`needs_webkit`); the no-FILES @smoke floor is Chromium-only.
Without Chromium PR #129's backend job installed node_modules and still exited 2 (`Executable
doesn't exist`, 362 s), and Chromium-only reds archive's WebKit cases on PR #142. The land-suite
job runs `scripts/edition_reel/tests`, whose page shots launch Chromium from that same tree.
The e2e job owns the smoke install command.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
SHARD_CHROMIUM_STEP = "Install Chromium (verify-changed shard selection)"
FALLBACK_BROWSER_STEP = "Install Chromium and WebKit (verify-changed tests-fe/fallback selection)"
SHARD_CACHE_STEP = "Cache Playwright Chromium (shard)"
FALLBACK_CACHE_STEP = "Cache Playwright browsers (fallback)"
LAND_SUITE_CHROMIUM_STEP = "Install Chromium (edition_reel shots)"
CHROMIUM_INSTALL = "npx playwright install chromium"
CACHE_ACTION = "actions/cache@0057852bfaa89a56745cba8c7296529d2fc39830"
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
    shard_jobs = [
        name
        for name, spec in jobs.items()
        if any(step.get("name") == SHARD_CHROMIUM_STEP for step in spec.get("steps") or [])
    ]
    fallback_jobs = [
        name
        for name, spec in jobs.items()
        if any(step.get("name") == FALLBACK_BROWSER_STEP for step in spec.get("steps") or [])
    ]
    assert shard_jobs == ["backend-test"], shard_jobs
    assert fallback_jobs == ["backend-fallback"], fallback_jobs
    for job_name, cache_step, browser_step, run_step in (
        (
            "backend-test",
            SHARD_CACHE_STEP,
            SHARD_CHROMIUM_STEP,
            "Run shard (observed)",
        ),
        (
            "backend-fallback",
            FALLBACK_CACHE_STEP,
            FALLBACK_BROWSER_STEP,
            "Run whole-suite fallback (observed)",
        ),
    ):
        cache_at, cache = _step_at(jobs[job_name], cache_step)
        chromium_at, chromium = _step_at(jobs[job_name], browser_step)
        run_at, _ = _step_at(jobs[job_name], run_step)
        assert cache.get("uses") == CACHE_ACTION, cache
        cache_with = cache.get("with") or {}
        assert cache_with.get("path") == "~/.cache/ms-playwright", cache
        assert "runner.os" in str(cache_with.get("key")) and "package-lock.json" in str(
            cache_with.get("key")
        ), cache
        assert chromium.get("working-directory") == "frontend", chromium
        run = str(chromium.get("run"))
        assert CHROMIUM_INSTALL in run, chromium
        assert cache_at < chromium_at < run_at, (
            f"Browsers must be cached/installed before the run that needs them: {job_name}"
        )
    shard_run = str(_step_at(jobs["backend-test"], SHARD_CHROMIUM_STEP)[1].get("run"))
    assert "--with-deps" not in shard_run and "webkit" not in shard_run, shard_run
    assert _step_at(jobs["backend-test"], SHARD_CACHE_STEP)[1]["with"]["key"] == (
        "playwright-${{ runner.os }}-chromium-${{ hashFiles('frontend/package-lock.json') }}"
    )
    fallback = _step_at(jobs["backend-fallback"], FALLBACK_BROWSER_STEP)[1]
    fallback_run = str(fallback.get("run"))
    assert (fallback.get("env") or {}).get(
        "NEEDS_WEBKIT"
    ) == "${{ needs.plan.outputs.needs_webkit }}", fallback
    assert 'if [ "$NEEDS_WEBKIT" = "true" ]; then' in fallback_run, fallback_run
    assert "npx playwright install --with-deps webkit" in fallback_run, fallback_run
    fallback_key = _step_at(jobs["backend-fallback"], FALLBACK_CACHE_STEP)[1]["with"]["key"]
    assert "needs_webkit == 'true' && 'chromium-webkit' || 'chromium'" in fallback_key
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
