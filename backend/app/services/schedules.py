"""A paper's schedule: read it, change it (docs/composition-engine.md; TASK-U0003).

The schedule is weekdays plus one local time, in the owner's account
timezone; the request never sets the timezone. A write stores the schedule
and its next slot together, so the scheduler and the "next edition" line read
the same value.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schedule import Schedule, next_slot, parse_days, parse_time, parse_timezone
from app.repositories.profiles import Profile, ProfileRepository


@dataclass(frozen=True)
class PaperSchedule:
    days: list[int]
    time: str
    timezone: str
    # UTC. None only for a stored schedule the scheduler cannot read.
    next_compose_at: datetime | None


def _view(profile: Profile) -> PaperSchedule:
    stored = profile.schedule
    return PaperSchedule(
        days=list(stored.get("days", [])),
        time=str(stored.get("time", "")),
        timezone=str(stored.get("timezone", "")),
        next_compose_at=profile.next_compose_at,
    )


async def get_schedule(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> PaperSchedule:
    return _view(await ProfileRepository(session, user_id=user_id).get(profile_id))


async def set_schedule(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    days: Sequence[int],
    time: str,
    now: datetime | None = None,
) -> PaperSchedule:
    """Store a validated schedule and its next slot. Raises `ValueError` on bad input."""
    profiles = ProfileRepository(session, user_id=user_id)
    await profiles.get(profile_id)  # 404 before anything else
    schedule = Schedule(
        days=parse_days(list(days)),
        time=parse_time(time),
        timezone=parse_timezone(await profiles.owner_timezone()),
    )
    updated = await profiles.update_schedule(
        profile_id,
        schedule=schedule.to_json(),
        next_compose_at=next_slot(schedule, now or datetime.now(UTC)),
    )
    return _view(updated)
