"""Prepare a first paper and seed its defaults."""

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.onboarding.catalog import STARTER_SOURCES
from app.repositories.profiles import Profile, ProfileRepository
from app.services.clock import resolve_now
from app.services.onboarding_account import lock_account
from app.services.onboarding_setup import follow_configured_defaults
from app.services.papers import get_or_create_default
from app.services.sources import add_substack


async def prepare_first_paper(
    session: AsyncSession, *, user_id: uuid.UUID, now: datetime | None = None
) -> Profile:
    """The paper onboarding works on, with the starter sources already followed.

    Only a genuinely new account (no live paper) gets a paper and its starter
    defaults. An existing paper is returned untouched: removed sources stay
    removed, a restored or cleared paper keeps its sources and schedule, and a
    user who already has a paper is never seeded on top. Locking the user
    serializes repeated calls. The caller commits.
    """
    await lock_account(session, user_id)
    captured = resolve_now(now)
    profiles = ProfileRepository(session, user_id=user_id)
    existing = await profiles.first()
    if existing is not None:
        return existing
    profile = await get_or_create_default(session, user_id=user_id, now=captured)
    for source in STARTER_SOURCES:
        await add_substack(
            session,
            user_id=user_id,
            now=captured,
            profile_id=profile.id,
            handle_or_url=source.publication_url,
            alias=source.alias,
            name=source.name,
            genre=source.genre,
        )
    await follow_configured_defaults(session, user_id=user_id, profile_id=profile.id, now=captured)
    return profile
