"""Whole-tree static checks CI owns beyond the landing floor.

`make land-check` covers changed-path owner tests, scoped linters and doc sweeps. The
whole-tree vulture @100 gate and the PII scrub run in no other workflow, so the
`static` job is their one owner; this test pins that shape as data and fails on a
deleted, renamed, duplicated or slow step.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]

STATIC_STEPS = (
    (
        "Dead code at 100% confidence (vulture)",
        "uv run vulture backend/app backend/thedailytea_sdk "
        "backend/vulture_whitelist.py --min-confidence 100",
    ),
    ("PII scrub (harness scrub)", "uv run harness/bin/harness.py scrub"),
)


def _workflow() -> dict[Any, Any]:
    loaded = yaml.safe_load((ROOT / ".github/workflows/verify.yml").read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), "verify.yml is not a mapping"
    return loaded


def _jobs(workflow: dict[Any, Any]) -> dict[Any, Any]:
    jobs = workflow.get("jobs")
    assert isinstance(jobs, dict), jobs
    return jobs


def test_static_job_owns_the_whole_tree_vulture_and_scrub_checks() -> None:
    static = _jobs(_workflow())["static"]
    steps = static["steps"]
    for name, command in STATIC_STEPS:
        matching = [step for step in steps if step.get("name") == name]
        assert len(matching) == 1, name
        assert command in matching[0].get("run", ""), name
        owners = [step.get("name") for step in steps if command in step.get("run", "")]
        assert owners == [name], name
    positions = [[s.get("name") for s in steps].index(name) for name, _ in STATIC_STEPS]
    assert positions == sorted(positions)


def test_static_job_has_no_services_and_a_short_ceiling() -> None:
    static = _jobs(_workflow())["static"]
    assert "services" not in static
    assert static["timeout-minutes"] == 5


def test_one_workflow_owner_for_each_check_and_nightly_keeps_its_ratchet() -> None:
    owners: dict[str, list[tuple[object, object, object]]] = {
        command: [] for _, command in STATIC_STEPS
    }
    for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(workflow, dict):
            continue
        for job_name, job in (workflow.get("jobs") or {}).items():
            for step in job.get("steps") or []:
                if not isinstance(step, dict):
                    continue
                run = step.get("run", "")
                for _, command in STATIC_STEPS:
                    if command in run:
                        owners[command].append((path.name, job_name, step.get("name")))
    for name, command in STATIC_STEPS:
        assert owners[command] == [("verify.yml", "static", name)], (name, owners[command])
    nightly = yaml.safe_load((ROOT / ".github/workflows/nightly.yml").read_text(encoding="utf-8"))
    runs = [
        step.get("run", "")
        for job in (nightly.get("jobs") or {}).values()
        for step in job.get("steps") or []
        if isinstance(step, dict)
    ]
    assert [run for run in runs if "scripts/vulture_ratchet.py" in run], "nightly ratchet is gone"
