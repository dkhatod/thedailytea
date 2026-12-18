"""The backend job installs the browser its verify-changed fallback launches.

`make tests-fe` — the no-FILES floor and any selected `.e2e.ts` — runs Playwright, and the
fallback is reachable from `make land-check`'s owner-tests. The happy path never needs Chromium,
so PR #129's backend job installed node_modules and still exited 2 (`Executable doesn't exist`,
362 s) on a frontend-touching diff. The e2e job owns the install command; this compares the two.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / ".github" / "workflows" / "verify.yml"
CHROMIUM_STEP = "Install Chromium (verify-changed's tests-fe fallback)"
CHROMIUM_INSTALL = "npx playwright install --with-deps chromium"
E2E_STEP = "Install Chromium"
FLOOR_STEP = "Landing floor (make land-check BASE=…)"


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
    assert with_browser == ["backend"], (
        "only the backend job runs verify-changed's `make tests-fe` fallback; the e2e job has "
        f"its own install step: {with_browser}"
    )
    chromium_at, chromium = _step_at(jobs["backend"], CHROMIUM_STEP)
    floor_at, _ = _step_at(jobs["backend"], FLOOR_STEP)
    assert chromium.get("working-directory") == "frontend", chromium
    assert chromium.get("run") == CHROMIUM_INSTALL, chromium
    assert chromium_at < floor_at, "Chromium is installed after the floor that needs it"
    _, e2e_install = _step_at(jobs["e2e"], E2E_STEP)
    assert e2e_install.get("run") == CHROMIUM_INSTALL, (
        f"the e2e job's Chromium install command changed: {e2e_install!r}"
    )
