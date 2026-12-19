"""The Bombadil trial's 10-night falsifier is an expiry a reader can run, not prose.

`docs/bombadil-trial-design.md` carries `**Delete after:** 2026-12-26`, ten nights after the
2026-12-16 approval. This file reads that date, checks it still equals approval + 10 nights, and
fails from the day after it until the trial is deleted (spec, dependency, make target, nightly
job). Running `uv run pytest scripts/tests/test_bombadil_trial.py -v` is the guard; its failure
message names the deletion list.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs" / "bombadil-trial-design.md"
DISPATCH = ROOT / ".github" / "workflows" / "bombadil-night-dispatch.yml"
NIGHTLY = ROOT / ".github" / "workflows" / "nightly.yml"
NIGHTS = 10


def _design() -> str:
    return DESIGN.read_text(encoding="utf-8")


def _approved() -> date:
    match = re.search(
        r"^\*\*Approval \(`Approved:`\):\*\*\s*(\d{4}-\d{2}-\d{2})",
        _design(),
        re.MULTILINE,
    )
    assert match, (
        "docs/bombadil-trial-design.md has no `**Approval (`Approved:`):** YYYY-MM-DD` line"
    )
    return date.fromisoformat(match.group(1))


def _delete_after() -> date:
    match = re.search(
        r"^\*\*Delete after:\*\*\s*`?(\d{4}-\d{2}-\d{2})`?",
        _design(),
        re.MULTILINE,
    )
    assert match, "docs/bombadil-trial-design.md has no `**Delete after:** YYYY-MM-DD` line"
    return date.fromisoformat(match.group(1))


def _expired(today: date, deadline: date) -> bool:
    """The day after `deadline` is the first day the trial must no longer exist."""
    return today > deadline


def test_the_falsifier_deadline_is_ten_nights_after_approval() -> None:
    assert (_delete_after() - _approved()).days == NIGHTS


def test_the_trial_is_deleted_once_the_falsifier_date_passes() -> None:
    deadline = _delete_after()
    assert not _expired(date.today(), deadline), (
        f"the Bombadil trial expired on {deadline.isoformat()} "
        f"(10 nights from {_approved().isoformat()}): delete "
        "frontend/bombadil/source-settings.ts, the @antithesishq/bombadil dependency, "
        "`make bombadil-sources`, the nightly bombadil-sources job, and "
        ".github/workflows/bombadil-night-dispatch.yml (on main too)"
    )


def test_the_expiry_guard_can_go_red() -> None:
    deadline = _delete_after()
    assert not _expired(deadline, deadline)
    assert _expired(date.fromordinal(deadline.toordinal() + 1), deadline)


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


def test_the_dispatch_window_is_nights_two_to_ten_and_nothing_else() -> None:
    doc = yaml.safe_load(DISPATCH.read_text(encoding="utf-8")) if DISPATCH.is_file() else {}
    assert doc, f"{DISPATCH.name} is missing"
    run = "\n".join(str(step.get("run", "")) for step in doc["jobs"]["dispatch"].get("steps", []))
    approved, deadline = _approved(), _delete_after()
    expected = [
        (approved + timedelta(days=1)).isoformat(),
        (deadline - timedelta(days=1)).isoformat(),
    ]
    assert sorted(set(re.findall(r"\d{4}-\d{2}-\d{2}", run))) == expected, (
        f"the dispatch date window must be nights 2-10 ({expected[0]}..{expected[1]}), the dates "
        "between Approved: and Delete after: in docs/bombadil-trial-design.md"
    )


def test_the_nightly_workflow_offers_the_trial_job_to_dispatch() -> None:
    doc = yaml.safe_load(NIGHTLY.read_text(encoding="utf-8"))
    triggers = _triggers(doc)
    assert "schedule" in triggers and "workflow_dispatch" in triggers, triggers
    run = "\n".join(
        str(step.get("run", "")) for step in doc["jobs"]["bombadil-sources"].get("steps", [])
    )
    assert "make bombadil-sources" in run


def test_the_trial_doc_names_the_dispatch_file_and_how_to_count_nights() -> None:
    text = _design()
    assert "bombadil-night-dispatch.yml" in text
    assert "gh run list" in text and "bombadil-sources" in text


def test_both_seeded_defect_proofs_and_evidence_are_committed() -> None:
    assert "a_secret_is_never_in_storage_or_the_console" in (
        ROOT / "frontend" / "bombadil" / "source-settings.ts"
    ).read_text(encoding="utf-8")
    for name in ("seeded-defect.sh", "seeded-defect.red.txt", "seeded-defect.trace"):
        assert (ROOT / "evidence" / "bombadil" / name).is_file(), name
