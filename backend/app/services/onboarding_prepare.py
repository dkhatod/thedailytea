"""Ensure the paper onboarding works on, without touching its sources."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.profiles import Profile, ProfileRepository
from app.services.onboarding_account import lock_account
from app.services.onboarding_repair import restore_default_paper_schedule
from app.services.papers import get_or_create_default


async def ensure_first_paper(
    session: AsyncSession, *, user_id: uuid.UUID, now: datetime
) -> Profile:
    """The paper onboarding works on; creates it once and never links sources.

    Locking the user serializes repeated calls. A pre-onboarding paper that
    already exists keeps its sources and links exactly as they are; only an
    unconfigured paper is brought onto the default schedule.
    """
    account = await lock_account(session, user_id)
    profiles = ProfileRepository(session, user_id=user_id)
    profile = await profiles.first()
    if profile is None:
        return await get_or_create_default(session, user_id=user_id, now=now)
    if account["onboarded_at"] is None:
        # why: bring a pre-onboarding paper onto the default schedule · docs/onboarding.md
        await restore_default_paper_schedule(
            session,
            profile_id=profile.id,
            user_id=user_id,
            timezone=account["timezone"],
            now=now,
        )
    return profile
