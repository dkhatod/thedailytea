"""Explicit revamp CI audit: nightly dispatch target, duplicate triggers, one prepush route."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import prepush  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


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
    key = "github.event.inputs.ref || github.ref_name"
    assert doc["run-name"] == "${{ " + key + " }}"
    assert key in doc["concurrency"]["group"]
    assert "|| github.ref }}" not in doc["concurrency"]["group"]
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
    assert key in coverage["concurrency"]["group"]
    assert "|| github.ref }}" not in coverage["concurrency"]["group"]
    ref_step = next(
        step for step in coverage["steps"] if step.get("name") == "Find previous nightly lake"
    )
    assert ref_step["env"]["REF_NAME"] == "${{ " + key + " }}"
    assert "select(.display_title == $branch)" in ref_step["run"]
    assert "head_branch" not in ref_step["run"]
    for job in ("e2e", "coverage", "slow-tests", "drills", "schemathesis", "guards", "deps"):
        assert job in doc["jobs"], job


def _evaluate_ref_expr(template: str, *, input_ref: str, ref_name: str) -> str:
    """Resolve the one canonical nightly ref expression for a dispatch context."""

    def repl(match: re.Match[str]) -> str:
        body = match.group(1).strip()
        if body == "github.workflow":
            return "nightly"
        assert body == "github.event.inputs.ref || github.ref_name", body
        return input_ref or ref_name

    return re.sub(r"\$\{\{(.*?)\}\}", repl, template)


def test_nightly_ref_key_is_one_canonical_queue_and_lake_identity() -> None:
    """Empty and explicit same-branch dispatch share queue/key; divergent inputs stay safe."""
    doc = yaml.safe_load((REPO / ".github/workflows/nightly.yml").read_text(encoding="utf-8"))
    top = doc["concurrency"]["group"]
    lake = doc["jobs"]["coverage"]["concurrency"]["group"]
    run_name = doc["run-name"]
    ref_step = next(
        step
        for step in doc["jobs"]["coverage"]["steps"]
        if step.get("name") == "Find previous nightly lake"
    )
    ref_name = ref_step["env"]["REF_NAME"]
    templates = (top, lake, run_name, ref_name)
    contexts = {
        "empty": {"input_ref": "", "ref_name": "revamp/backend-revamp"},
        "explicit": {"input_ref": "revamp/backend-revamp", "ref_name": "revamp/backend-revamp"},
        "divergent": {"input_ref": "revamp/backend-revamp", "ref_name": "main"},
    }
    resolved = {
        name: [_evaluate_ref_expr(t, **ctx) for t in templates] for name, ctx in contexts.items()
    }
    assert resolved["empty"] == resolved["explicit"] == resolved["divergent"], resolved
    empty_top, empty_lake, empty_run, empty_ref = resolved["empty"]
    assert empty_top == "nightly-revamp/backend-revamp"
    assert empty_lake == "nightly-lake-revamp/backend-revamp"
    assert empty_run == empty_ref == "revamp/backend-revamp"
    other = {"input_ref": "other/branch", "ref_name": "main"}
    other_lake = _evaluate_ref_expr(lake, **other)
    other_run = _evaluate_ref_expr(run_name, **other)
    assert other_lake != empty_lake
    assert other_run != empty_run
    assert "select(.display_title == $branch)" in ref_step["run"]
    assert "head_branch" not in ref_step["run"]
    sample = {
        "workflow_runs": [
            {"id": 2, "head_branch": "main", "display_title": "other/branch"},
            {"id": 1, "head_branch": "main", "display_title": "revamp/backend-revamp"},
            {
                "id": 3,
                "head_branch": "revamp/backend-revamp",
                "display_title": "revamp/backend-revamp",
            },
        ]
    }
    ids = [run["id"] for run in sample["workflow_runs"] if run["display_title"] == empty_ref]
    assert ids == [1, 3]


def test_verify_has_one_pr_run_no_lane_push_and_distinct_event_concurrency() -> None:
    doc = yaml.safe_load((REPO / ".github/workflows/verify.yml").read_text(encoding="utf-8"))
    triggers = _triggers(doc)
    assert set(triggers) == {"workflow_dispatch", "pull_request", "push"}, triggers
    branches = triggers["push"]["branches"]
    assert branches == ["main", "land/**"], branches
    assert "merge_group" not in triggers
    group = doc["concurrency"]["group"]
    assert "${{ github.event_name }}" in group and "${{ github.ref }}" in group
    backend = doc["jobs"]["backend-floor"]
    checkout = next(
        step
        for step in backend["steps"]
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.head.sha || github.sha }}"
    expected = {"backend", "backend-floor", "static", "frontend", "e2e", "security"}
    expected |= {"docker-boot", "env-matrix", "drills", "telemetry"}
    assert expected <= set(doc["jobs"]), expected - set(doc["jobs"])


def test_public_docs_name_one_local_prepush_route() -> None:
    tooling = (REPO / "docs/tooling.md").read_text(encoding="utf-8")
    assert "| `make prepush [BASE=<sha>]` |" in tooling
    assert "| `make land-check [BASE=<sha>]` |" not in tooling
    testing = (REPO / "docs/testing-visibility.md").read_text(encoding="utf-8")
    assert "make prepush" in testing
    assert "places = false" in testing
    agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    assert "pre-PR/pre-push floor" not in agents
    assert "make prepush" in agents
    assert "CI/lander floor" in agents
    explained = proc.run(
        [sys.executable, "scripts/explain.py", "ci-land-check"], cwd=REPO, timeout=60
    )
    assert explained.code == 0, explained.stderr
    assert "make prepush" in explained.stdout
    assert "before pushing with bare `make land-check`" not in explained.stdout
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    assert "This is the single local pre-PR/pre-push gate too" not in makefile
    assert "This is the single local pre-PR/pre-push gate instead" not in makefile
    assert "gh workflow run nightly.yml --ref revamp/backend-revamp" in tooling
    assert "not reproduced locally" in tooling
    assert "aggregator" in tooling
