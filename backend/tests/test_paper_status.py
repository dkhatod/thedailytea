"""`paper_status` and `edition_notes`: one status, fixed precedence (TASK-U0004).

Pure: no database. One fact set per code, the precedence between them, and the
fallthroughs that must never be silent.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.core.paper_status import (
    ComposeJob,
    LatestEdition,
    PaperFacts,
    edition_notes,
    paper_status,
)

NOW = datetime(2026, 11, 6, 7, 10, tzinfo=UTC)
SLOT = datetime(2026, 11, 6, 7, 0, tzinfo=UTC)
NEXT = datetime(2026, 11, 9, 7, 0, tzinfo=UTC)
YESTERDAY = LatestEdition(number=4, composed_at=SLOT - timedelta(days=1), trigger="schedule")

ON_TRACK = PaperFacts(
    now=NOW,
    worker_alive=True,
    next_compose_at=NEXT,
    job=ComposeJob(id=7, state="succeeded", last_error=None, run_at=SLOT),
    edition=LatestEdition(number=5, composed_at=SLOT + timedelta(seconds=3), trigger="schedule"),
)


def _job(state: str, error: str | None = None) -> ComposeJob:
    return ComposeJob(id=7, state=state, last_error=error, run_at=SLOT)


def _code(facts: PaperFacts) -> str | None:
    status = paper_status(facts)
    return None if status is None else status["code"]


def test_on_track_has_no_status() -> None:
    assert paper_status(ON_TRACK) is None


def test_no_job_yet_and_slot_in_future_has_no_status() -> None:
    assert paper_status(replace(ON_TRACK, job=None, edition=None)) is None


def test_worker_down_is_press_stopped() -> None:
    status = paper_status(replace(ON_TRACK, worker_alive=False))
    assert status == {"kind": "paper_status", "code": "press_stopped", "params": {}}


def test_pending_job_after_its_slot_is_running_late() -> None:
    status = paper_status(replace(ON_TRACK, job=_job("pending"), edition=YESTERDAY))
    assert status is not None
    assert status["code"] == "running_late"
    assert status["params"] == {"slot": SLOT.isoformat()}


def test_running_job_is_running_late() -> None:
    assert _code(replace(ON_TRACK, job=_job("running"), edition=YESTERDAY)) == "running_late"


def test_slot_passed_but_not_yet_queued_is_running_late() -> None:
    facts = replace(ON_TRACK, next_compose_at=NOW - timedelta(minutes=1))
    assert _code(facts) == "running_late"


def test_compose_failed_is_edition_failed_with_next_slot() -> None:
    status = paper_status(
        replace(ON_TRACK, job=_job("failed", "compose_failed"), edition=YESTERDAY)
    )
    assert status is not None
    assert status["code"] == "edition_failed"
    assert status["params"] == {"next_compose_at": NEXT.isoformat()}


@pytest.mark.parametrize(
    ("job", "ref"),
    [
        (_job("dead", "stale_running"), "dead:7"),
        (_job("failed", "bad_payload"), "bad_payload:7"),
        (_job("failed", None), "unknown:7"),
        (_job("mystery"), "mystery:7"),
    ],
)
def test_unrecoverable_jobs_are_unavailable(job: ComposeJob, ref: str) -> None:
    status = paper_status(replace(ON_TRACK, job=job, edition=YESTERDAY))
    assert status == {"kind": "paper_status", "code": "unavailable", "params": {"ref": ref}}


def test_no_next_slot_is_unavailable() -> None:
    status = paper_status(replace(ON_TRACK, next_compose_at=None))
    assert status == {
        "kind": "paper_status",
        "code": "unavailable",
        "params": {"ref": "no_schedule"},
    }


def test_ref_never_carries_free_text() -> None:
    job = _job("failed", "Traceback: secret token=abc in /home/x")
    status = paper_status(replace(ON_TRACK, job=job, edition=YESTERDAY))
    assert status is not None
    assert status["params"]["ref"] == "unknown:7"


def test_a_later_edition_settles_a_failed_job() -> None:
    manual = LatestEdition(number=5, composed_at=SLOT + timedelta(minutes=5), trigger="manual")
    assert (
        paper_status(replace(ON_TRACK, job=_job("failed", "compose_failed"), edition=manual))
        is None
    )


def test_a_later_edition_settles_a_dead_job() -> None:
    manual = LatestEdition(number=5, composed_at=SLOT + timedelta(minutes=5), trigger="manual")
    assert paper_status(replace(ON_TRACK, job=_job("dead"), edition=manual)) is None


@pytest.mark.parametrize(
    ("facts", "code"),
    [
        # press_stopped beats everything.
        (replace(ON_TRACK, worker_alive=False, next_compose_at=None), "press_stopped"),
        (
            replace(ON_TRACK, worker_alive=False, job=_job("failed", "compose_failed")),
            "press_stopped",
        ),
        (
            replace(ON_TRACK, worker_alive=False, job=_job("pending"), edition=YESTERDAY),
            "press_stopped",
        ),
        # unavailable beats edition_failed and running_late.
        (
            replace(ON_TRACK, next_compose_at=None, job=_job("failed", "compose_failed")),
            "unavailable",
        ),
        (
            replace(ON_TRACK, next_compose_at=None, job=_job("pending"), edition=YESTERDAY),
            "unavailable",
        ),
        # edition_failed beats a passed-but-unqueued next slot.
        (
            replace(
                ON_TRACK,
                next_compose_at=NOW - timedelta(minutes=1),
                job=_job("failed", "compose_failed"),
                edition=YESTERDAY,
            ),
            "edition_failed",
        ),
    ],
)
def test_precedence(facts: PaperFacts, code: str) -> None:
    assert _code(facts) == code


def test_catchup_edition_has_a_note() -> None:
    late = LatestEdition(number=5, composed_at=SLOT + timedelta(hours=2), trigger="catchup")
    assert edition_notes(replace(ON_TRACK, edition=late)) == [
        {
            "kind": "edition_note",
            "code": "catchup",
            "params": {"edition_number": 5, "composed_at": late.composed_at.isoformat()},
        }
    ]


@pytest.mark.parametrize("trigger", ["schedule", "manual"])
def test_on_time_editions_have_no_note(trigger: str) -> None:
    edition = replace(YESTERDAY, trigger=trigger)
    assert edition_notes(replace(ON_TRACK, edition=edition)) == []


def test_no_edition_has_no_note() -> None:
    assert edition_notes(replace(ON_TRACK, edition=None)) == []
