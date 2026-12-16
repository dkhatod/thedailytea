"""The Bombadil trial's 10-night falsifier is an expiry a reader can run, not prose.

`docs/bombadil-trial-design.md` carries `**Delete after:** 2026-12-26`, ten nights after the
2026-12-16 approval. This file reads that date, checks it still equals approval + 10 nights, and
fails from the day after it until the trial is deleted (spec, dependency, make target, nightly
job). Running `uv run pytest scripts/tests/test_bombadil_trial.py -v` is the guard; its failure
message names the deletion list.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGN = ROOT / "docs" / "bombadil-trial-design.md"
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
        "`make bombadil-sources`, and the nightly bombadil-sources job"
    )


def test_the_expiry_guard_can_go_red() -> None:
    deadline = _delete_after()
    assert not _expired(deadline, deadline)
    assert _expired(date.fromordinal(deadline.toordinal() + 1), deadline)


def test_both_seeded_defect_proofs_and_evidence_are_committed() -> None:
    assert "a_secret_is_never_in_storage_or_the_console" in (
        ROOT / "frontend" / "bombadil" / "source-settings.ts"
    ).read_text(encoding="utf-8")
    for name in ("seeded-defect.sh", "seeded-defect.red.txt", "seeded-defect.trace"):
        assert (ROOT / "evidence" / "bombadil" / name).is_file(), name
