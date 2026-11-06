"""A paper's status: why it is late or missing (TASK-U0004).

Gathers the facts from state that already exists and hands them to the pure
`app.core.paper_status`. Nothing is stored: the status is derived on every
read, so it cannot outlive its cause.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.paper_status import PaperFacts, Reason, edition_notes, paper_status
from app.repositories.paper_status import PaperStatusRepository
from app.repositories.profiles import ProfileRepository
from app.services.jobs import worker_is_alive


@dataclass(frozen=True)
class PaperStatus:
    status: Reason | None
    notes: list[Reason]


async def get_paper_status(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    now: datetime | None = None,
) -> PaperStatus:
    """Raises `NotFoundError` for a paper that is not the user's."""
    now = now or datetime.now(UTC)
    profile = await ProfileRepository(session, user_id=user_id).get(profile_id)
    reads = PaperStatusRepository(session, user_id=user_id)
    facts = PaperFacts(
        now=now,
        worker_alive=await worker_is_alive(session),
        next_compose_at=profile.next_compose_at,
        job=await reads.latest_due_compose_job(profile_id, now=now),
        edition=await reads.latest_edition(profile_id),
    )
    return PaperStatus(status=paper_status(facts), notes=edition_notes(facts))
