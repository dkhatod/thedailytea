"""Explicit revamp CI audit: nightly dispatch target, duplicate triggers, one prepush route."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import prepush  # noqa: E402  # pyrefly: ignore[missing-import]


def _triggers(doc: dict) -> dict:
    triggers = doc.get("on", doc.get(True))
    assert isinstance(triggers, dict), "workflow has no on: mapping"
    return triggers


def test_shipped_workflows_pass_the_revamp_audit() -> None:
    code, lines = prepush.audit_workflows(REPO)
    assert code == 0, "\n".join(lines)


def test_nightly_dispatch_accepts_an_explicit_ref_and_every_checkout_honours_it() -> None:
    doc = yaml.safe_load((REPO / ".github/workflows/nightly.yml").read_text(encoding="utf-8"))
    triggers = _triggers(doc)
    assert set(triggers) == {"schedule", "workflow_dispatch"}, triggers
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert inputs["ref"]["default"] == ""
    assert "revamp/backend-revamp" in inputs["ref"]["description"]
    assert "github.event.inputs.ref" in doc["concurrency"]["group"]
    checkouts = [
        step
        for job in doc["jobs"].values()
        for step in job.get("steps", [])
        if str(step.get("uses", "")).startswith("actions/checkout@")
    ]
    assert checkouts
    for step in checkouts:
        assert "github.event.inputs.ref" in str(step.get("with", {}).get("ref", "")), step
    coverage = doc["jobs"]["coverage"]
    assert "github.event.inputs.ref" in coverage["concurrency"]["group"]
    ref_step = next(
        step for step in coverage["steps"] if step.get("name") == "Find previous nightly lake"
    )
    assert "github.event.inputs.ref" in ref_step["env"]["REF_NAME"]
    for job in ("e2e", "coverage", "slow-tests", "drills", "schemathesis", "guards", "deps"):
        assert job in doc["jobs"], job


def test_verify_has_one_pr_run_no_lane_push_and_distinct_event_concurrency() -> None:
    doc = yaml.safe_load((REPO / ".github/workflows/verify.yml").read_text(encoding="utf-8"))
    triggers = _triggers(doc)
    assert set(triggers) == {"workflow_dispatch", "pull_request", "push"}, triggers
    branches = triggers["push"]["branches"]
    assert branches == ["main", "land/**"], branches
    assert "merge_group" not in triggers
    group = doc["concurrency"]["group"]
    assert "${{ github.event_name }}" in group and "${{ github.ref }}" in group
    backend = doc["jobs"]["backend"]
    checkout = next(
        step
        for step in backend["steps"]
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.head.sha || github.sha }}"
    for job in ("static", "frontend", "e2e", "security", "docker-boot", "env-matrix"):
        assert job in doc["jobs"], job


def test_public_docs_name_one_local_prepush_route() -> None:
    tooling = (REPO / "docs/tooling.md").read_text(encoding="utf-8")
    assert "| `make prepush [BASE=<sha>]` |" in tooling
    assert "| `make land-check [BASE=<sha>]` |" not in tooling
    assert "make prepush" in (REPO / "docs/testing-visibility.md").read_text(encoding="utf-8")
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    assert "This is the single local pre-PR/pre-push gate too" not in makefile
    assert "gh workflow run nightly.yml --ref revamp/backend-revamp" in tooling
    assert "not reproduced locally" in tooling
    assert "aggregator" in tooling
