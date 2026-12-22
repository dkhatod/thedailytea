"""Prepare a first paper and seed its defaults."""

import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.onboarding.catalog import STARTER_SOURCES
from app.repositories.profiles import Profile, ProfileRepository
from app.repositories.sources import SourceRepository
from app.services.clock import resolve_now
from app.services.onboarding_repair import restore_default_paper_schedule
from app.services.onboarding_setup import follow_configured_defaults
from app.services.papers import get_or_create_default
from app.services.sources import add_substack


async def prepare_first_paper(
    session: AsyncSession, *, user_id: uuid.UUID, now: datetime | None = None
) -> Profile:
    """The paper onboarding works on, with the starter sources already followed.

    Safe to call again and again. Locking the user serializes repeated calls.
    The starter set is followed once, when the paper has never had a source:
    a source the user later removes stays removed, and a user who already
    follows something is not given defaults on top. The caller commits.
    """
    user = await session.execute(
        text("SELECT timezone, onboarded_at FROM users WHERE id = :u FOR UPDATE"),
        {"u": user_id},
    )
    account = user.mappings().first()
    if account is None:
        raise ValueError("user not found")

    captured = resolve_now(now)
    profiles = ProfileRepository(session, user_id=user_id)
    profile = await profiles.first()
    if profile is None:
        profile = await get_or_create_default(session, user_id=user_id, now=captured)
    elif account["onboarded_at"] is None:
        # why: bring a pre-onboarding paper onto the default schedule · docs/onboarding.md
        await restore_default_paper_schedule(
            session,
            profile_id=profile.id,
            user_id=user_id,
            timezone=account["timezone"],
            now=captured,
        )

    sources = SourceRepository(session, user_id=user_id)
    if account["onboarded_at"] is None and not await sources.ever_linked(profile.id):
        for source in STARTER_SOURCES:
            await add_substack(
                session,
                user_id=user_id,
                now=captured,
                profile_id=profile.id,
                handle_or_url=source.publication_url,
                alias=source.alias,
                name=source.name,
            )
    if account["onboarded_at"] is None:
        await follow_configured_defaults(
            session, user_id=user_id, profile_id=profile.id, now=captured
        )
    return profile
