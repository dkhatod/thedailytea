"""A paper's status: why it is late or missing (TASK-U0004).

Gathers the facts from state that already exists and hands them to the pure
`app.core.paper_status`. Nothing is stored: the status is derived on every
read, so it cannot outlive its cause. One captured press instant evaluates the
window, reports `as_of`, and drives the worker heartbeat comparison.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.paper_status import PaperFacts, Reason, edition_notes, paper_status
from app.repositories.paper_status import PaperStatusRepository
from app.repositories.profiles import ProfileRepository
from app.schemas.paper_status import PaperStatusOut, StatusReason
from app.services.clock import resolve_now
from app.services.edition_day import paper_timezone
from app.services.worker_health import worker_is_alive


@dataclass(frozen=True)
class PaperStatus:
    as_of: datetime
    status: Reason | None
    notes: list[Reason]


def paper_status_out(result: PaperStatus) -> PaperStatusOut:
    """The wire shape of one evaluated status."""
    return PaperStatusOut(
        as_of=result.as_of,
        status=StatusReason(**result.status) if result.status is not None else None,
        notes=[StatusReason(**note) for note in result.notes],
    )


async def get_paper_status(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    now: datetime | None = None,
) -> PaperStatus:
    """Raises `NotFoundError` for a paper that is not the user's."""
    captured = resolve_now(now)
    profile = await ProfileRepository(session, user_id=user_id).get(profile_id)
    reads = PaperStatusRepository(session, user_id=user_id)
    facts = PaperFacts(
        now=captured,
        worker_alive=await worker_is_alive(session, now=captured),
        next_compose_at=profile.next_compose_at,
        job=await reads.latest_due_compose_job(profile_id, now=captured),
        edition=await reads.latest_edition(profile_id),
        timezone_valid=paper_timezone(profile.schedule) is not None,
    )
    return PaperStatus(as_of=captured, status=paper_status(facts), notes=edition_notes(facts))
