"""The Bombadil trial's live surfaces: the night dispatch, nightly job and seeded secret invariant.

The trial design page and evidence artifacts were removed with the tracked process docs; these
checks cover what remains live: the two workflows and the seeded secret-leak property in
`frontend/bombadil/source-settings.ts`.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DISPATCH = ROOT / ".github" / "workflows" / "bombadil-night-dispatch.yml"
NIGHTLY = ROOT / ".github" / "workflows" / "nightly.yml"


def _triggers(doc: dict) -> dict:
    """The `on:` mapping; PyYAML reads the bare key `on` as boolean True (YAML 1.1)."""
    triggers = doc.get("on", doc.get(True))
    assert isinstance(triggers, dict), "workflow has no on: mapping"
    return triggers


def test_the_night_dispatch_runs_nightly_on_land_final5_only() -> None:
    assert DISPATCH.is_file(), (
        f"{DISPATCH.name} is missing: without it, nights 2-10 have no dispatcher on main"
    )
    doc = yaml.safe_load(DISPATCH.read_text(encoding="utf-8"))
    triggers = _triggers(doc)
    assert set(triggers) == {"schedule", "workflow_dispatch"}, triggers
    assert len(triggers["schedule"]) == 1
    minute, hour, dom, month, dow = triggers["schedule"][0]["cron"].split()
    assert (dom, month, dow) == ("*", "*", "*"), "the dispatch must be daily"
    assert minute.isdigit() and hour.isdigit()
    assert list(doc["jobs"]) == ["dispatch"], "one small job, no other surface to blast"
    job = doc["jobs"]["dispatch"]
    assert not doc.get("permissions"), "the workflow-level token keeps no scope"
    assert job["permissions"] == {"actions": "write"}, "actions: write on the dispatch job alone"
    steps = job["steps"]
    assert [step.get("uses") for step in steps if step.get("uses")] == [], (
        "the dispatch is one preinstalled `gh` command; no third-party action to pin"
    )
    run = "\n".join(str(step.get("run", "")) for step in steps)
    assert "gh workflow run nightly.yml" in run
    assert "--ref land/final5" in run
    assert any(step.get("env", {}).get("GH_TOKEN") == "${{ github.token }}" for step in steps)


def test_the_nightly_workflow_offers_the_trial_job_to_dispatch() -> None:
    doc = yaml.safe_load(NIGHTLY.read_text(encoding="utf-8"))
    triggers = _triggers(doc)
    assert "schedule" in triggers and "workflow_dispatch" in triggers, triggers
    run = "\n".join(
        str(step.get("run", "")) for step in doc["jobs"]["bombadil-sources"].get("steps", [])
    )
    assert "make bombadil-sources" in run


def test_the_seeded_secret_invariant_stays_in_source_settings() -> None:
    text = (ROOT / "frontend" / "bombadil" / "source-settings.ts").read_text(encoding="utf-8")
    assert "a_secret_is_never_in_storage_or_the_console" in text
