"""Option A gate trim: one per-change gate and one authoritative full Python suite.

Owner decision 21 Dec 2026: `make verify-changed BASE=<sha>` is the landing/per-change
gate; `land-check` stays the cheap structural floor including owner-tests=verify-changed; the
whole Python suite is an optional/manual truth run (`workflow_dispatch` only), never on push or
pull request and never a landing gate. These assertions pin the workflow shape that implements
it, against regression back to duplicate backend suites or a push-blocking land-suite.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _verify_job(job: str) -> str:
    text = (ROOT / ".github/workflows/verify.yml").read_text()
    match = re.search(rf"^  {job}:\n.*?^(?=  [\w-]+:\n|\Z)", text, re.M | re.S)
    assert match, job
    return match.group(0)


def _step_block(section: str, name: str) -> str:
    match = re.search(
        rf"^      - name: {re.escape(name)}\n.*?^(?=      - (?:name|uses):|\Z)",
        section,
        re.M | re.S,
    )
    assert match, name
    return match.group(0)


def test_backend_runs_no_duplicate_full_suite_and_keeps_structural_floor() -> None:
    section = _verify_job("backend")
    verify = (ROOT / ".github/workflows/verify.yml").read_text()
    # why: the duplicate observed suites and their deferred verdict are gone · r12-ci-time
    for gone in (
        "Fast tests (backend/tests",
        "Run slow tests",
        "id: backend-fast",
        "id: backend-slow",
        "CI_BACKEND_FAST_RC",
        "CI_BACKEND_SLOW_RC",
        "Test gate verdict (observed rc)",
    ):
        assert gone not in section, gone
    # why: the floor keeps land-check owner-tests=verify-changed and CI-only gates · r12-ci-time
    step = _step_block(section, "Landing floor (make land-check BASE=…)")
    assert "make land-check BASE=" in step
    for present in (
        "OpenAPI/client drift",
        "Audit Python dependencies",
        "Import-linter",
        "Fault drills (absent corpus/models, drifted DB)",
        "Seam gate (executable check per touched seam, explicit base)",
    ):
        assert present in section, present
    # why: land-suite is optional/manual truth only, never push/PR and never blocking landing · r12-receipt
    land_suite = _verify_job("land-suite")
    assert "make land-suite" in land_suite
    guard = "if: github.event_name == 'workflow_dispatch'"
    assert guard in land_suite
    assert "refs/heads/land/" not in land_suite
    assert "timeout-minutes: 35" in land_suite
    assert verify.count("- name: Full suite and receipt (make land-suite)") == 1
