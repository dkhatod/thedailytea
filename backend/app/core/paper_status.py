"""Why a paper is late or missing: one status, derived (TASK-U0004).

Pure and I/O-free. The service gathers `PaperFacts` from state that already
exists (the worker heartbeat, the paper's `next_compose_at`, its latest due
scheduled compose job, its latest edition); this module turns them into at
most one status reason and the notes on the latest edition.

Reasons are `{kind, code, params}`, never prose (docs/composition-engine.md); the
frontend owns the sentences.

**One status, fixed precedence.** When more than one applies, the first wins:

1. `press_stopped` — no worker heartbeat: no paper can be made at all.
2. `unavailable` — the catch-all for anything the reader cannot fix: no next
   slot (a schedule the scheduler cannot read), a `dead` job, or a failed job
   whose error is not a known compose failure.
3. `edition_failed` — the slot's compose ran and failed (`compose_failed`).
4. `running_late` — the slot passed and its edition is not here yet.

A job is **settled** once an edition was composed at or after it was due (a
manual "Generate my paper", say). A settled job raises nothing: the reader has
a paper.

**Notes** attach to the latest edition, not to the paper: `catchup` says that
edition was printed late.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

STATUS_KIND = "paper_status"
NOTE_KIND = "edition_note"

PRESS_STOPPED = "press_stopped"
UNAVAILABLE = "unavailable"
EDITION_FAILED = "edition_failed"
RUNNING_LATE = "running_late"
CATCHUP = "catchup"

# The worker's error code for a compose that raised (`app.worker._run_compose`).
COMPOSE_FAILED = "compose_failed"

# A `{ref}` is shown to the reader: only a known-safe code shape gets through.
_SAFE_CODE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")

Reason = dict[str, Any]


@dataclass(frozen=True)
class ComposeJob:
    """The paper's latest *due* scheduled compose job (`run_at <= now`)."""

    id: int
    state: str  # pending | running | succeeded | failed | dead
    last_error: str | None
    run_at: datetime


@dataclass(frozen=True)
class LatestEdition:
    number: int
    composed_at: datetime
    trigger: str  # schedule | manual | catchup


@dataclass(frozen=True)
class PaperFacts:
    now: datetime
    worker_alive: bool
    next_compose_at: datetime | None
    job: ComposeJob | None
    edition: LatestEdition | None


def _reason(kind: str, code: str, **params: object) -> Reason:
    return {"kind": kind, "code": code, "params": params}


def _ref(code: str | None, job_id: int) -> str:
    safe = code if code is not None and _SAFE_CODE.match(code) else "unknown"
    return f"{safe}:{job_id}"


def _settled(job: ComposeJob, edition: LatestEdition | None) -> bool:
    return edition is not None and edition.composed_at >= job.run_at


def paper_status(facts: PaperFacts) -> Reason | None:
    """The one status to show, or `None` when the paper is on track."""
    if not facts.worker_alive:
        return _reason(STATUS_KIND, PRESS_STOPPED)

    job = facts.job if facts.job is not None and not _settled(facts.job, facts.edition) else None

    if facts.next_compose_at is None:
        return _reason(STATUS_KIND, UNAVAILABLE, ref="no_schedule")
    if job is not None and job.state == "dead":
        return _reason(STATUS_KIND, UNAVAILABLE, ref=_ref("dead", job.id))
    if job is not None and job.state == "failed":
        if job.last_error == COMPOSE_FAILED:
            return _reason(
                STATUS_KIND, EDITION_FAILED, next_compose_at=facts.next_compose_at.isoformat()
            )
        return _reason(STATUS_KIND, UNAVAILABLE, ref=_ref(job.last_error, job.id))
    if job is not None and job.state in ("pending", "running"):
        return _reason(STATUS_KIND, RUNNING_LATE, slot=job.run_at.isoformat())
    if facts.next_compose_at <= facts.now:
        # Due, but the scheduler has not queued it yet (a backlog of papers).
        return _reason(STATUS_KIND, RUNNING_LATE, slot=facts.next_compose_at.isoformat())
    if job is not None and job.state not in ("succeeded",):
        # A state this module does not know: say something rather than nothing.
        return _reason(STATUS_KIND, UNAVAILABLE, ref=_ref(job.state, job.id))
    return None


def edition_notes(facts: PaperFacts) -> list[Reason]:
    """Notes on the latest edition: `catchup` when it was printed late."""
    edition = facts.edition
    if edition is None or edition.trigger != CATCHUP:
        return []
    return [
        _reason(
            NOTE_KIND,
            CATCHUP,
            edition_number=edition.number,
            composed_at=edition.composed_at.isoformat(),
        )
    ]
