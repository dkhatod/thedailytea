"""Option A gate trim: one per-change gate and one authoritative full Python suite.

Owner decision 21 Dec 2026: `make verify-changed BASE=<sha>` is the landing/per-change
gate; `land-check` stays the cheap structural floor including owner-tests=verify-changed; the
whole Python suite is an optional/manual truth run (`workflow_dispatch` only), never on push or
pull request and never a landing gate. These assertions pin the workflow shape that implements
it, against regression back to duplicate backend suites or a push-blocking land-suite.

Root fix 1 of `ci-root-cause-audit-1`: a lane SHA runs verify once, as its pull request, not
also as a lane push with a stale receipt as the floor base; main/land/** keep their push gate.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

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
    backend = _verify_job("backend")
    floor = _verify_job("backend-floor")
    static = _verify_job("static")
    security = _verify_job("security")
    drills = _verify_job("drills")
    telemetry = _verify_job("telemetry")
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
        assert gone not in floor, gone
    # why: the floor keeps land-check owner-tests=verify-changed · r12-ci-time
    step = _step_block(floor, "Landing floor (make land-check BASE=…)")
    assert "make land-check BASE=" in step
    for present in (
        "OpenAPI/client drift",
        "Import-linter",
        "Seam gate (executable check per touched seam, explicit base)",
    ):
        assert present in static, present
    assert "Audit Python dependencies" in security
    assert "Fault drills (absent corpus/models, drifted DB)" in drills
    assert "Record selector shadow selection" in telemetry
    assert "Upload visibility evidence" in telemetry
    assert "make land-check" not in backend
    # why: land-suite is optional/manual truth only · r12-receipt
    land_suite = _verify_job("land-suite")
    assert "make land-suite" in land_suite
    guard = "if: github.event_name == 'workflow_dispatch'"
    assert guard in land_suite
    assert "refs/heads/land/" not in land_suite
    assert "timeout-minutes: 35" in land_suite
    assert verify.count("- name: Full suite and receipt (make land-suite)") == 1


def _workflow() -> dict[Any, Any]:
    loaded = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
    )
    assert isinstance(loaded, dict), "verify.yml is not a mapping"
    return loaded


def _triggers(workflow: dict[Any, Any]) -> dict[Any, Any]:
    # why: PyYAML reads an unquoted YAML 1.1 `on:` key as boolean True · ci-root-cause-audit-1
    triggers = workflow.get("on", workflow.get(True))
    assert isinstance(triggers, dict), triggers
    return triggers


def test_a_lane_sha_runs_verify_once_as_a_pull_request_not_also_on_push() -> None:
    triggers = _triggers(_workflow())
    push = triggers.get("push")
    assert isinstance(push, dict), push
    branches = push.get("branches")
    assert branches == ["main", "land/**"], (
        "lane pushes must not trigger verify: a lane's PR is its one full run (before, "
        f"lane/** pushed both events with different floor bases): {branches!r}"
    )
    assert "pull_request" in triggers and triggers["pull_request"] is None, (
        "pull_request stays unfiltered so every lane PR gets exactly one required verify run"
    )
    assert "workflow_dispatch" in triggers, "an un-PR'd lane keeps a manual dispatch path"


def test_concurrency_separates_events_and_cancels_only_a_same_pr_or_ref_rerun() -> None:
    concurrency = _workflow().get("concurrency")
    assert isinstance(concurrency, dict), concurrency
    group = concurrency.get("group")
    assert group == "${{ github.workflow }}-${{ github.event_name }}-${{ github.ref }}", (
        "the group keys on event and ref: pull_request's refs/pull/<N>/merge is unique per "
        "PR (a new commit supersedes the old run), pushes/manual runs key by branch ref, and "
        f"events cannot cancel one another across different compare bases: {group!r}"
    )
    assert concurrency.get("cancel-in-progress") is True, concurrency
