"""Papers: the default-paper stand-in and the paper's source list.

STAND-IN for the onboarding story (docs/onboarding.md §2): until onboarding
creates a paper from a preset, `get_or_create_default` gives a user one the
first time they need it. Onboarding should call this same function (or replace
its body) so there is one creation path.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.papers import DEFAULT_PAPER_NAME, default_schedule, layout_preset
from app.core.schedule import compute_next_compose_at
from app.repositories.profiles import Profile, ProfileRepository
from app.repositories.sources import LinkedSource, SourceRepository


async def get_or_create_default(session: AsyncSession, *, user_id: uuid.UUID) -> Profile:
    """The user's first paper, created from the default layout if they have none.

    A per-user advisory lock stops two concurrent first requests from both
    creating a paper. The caller commits.
    """
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"default-paper:{user_id}"},
    )
    profiles = ProfileRepository(session, user_id=user_id)
    existing = await profiles.first()
    if existing is not None:
        return existing
    schedule = default_schedule(await profiles.owner_timezone())
    return await profiles.create(
        name=DEFAULT_PAPER_NAME,
        layout=layout_preset("front_page"),
        schedule=schedule,
        next_compose_at=compute_next_compose_at(schedule, datetime.now(UTC)),
    )


async def get_paper(session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID) -> Profile:
    """Return an owned paper; another user's paper is not found."""
    return await ProfileRepository(session, user_id=user_id).get(profile_id)


async def list_paper_sources(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> list[LinkedSource]:
    """The paper's sources with health and latest run. 404 if not theirs."""
    await ProfileRepository(session, user_id=user_id).get(profile_id)
    return await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)
