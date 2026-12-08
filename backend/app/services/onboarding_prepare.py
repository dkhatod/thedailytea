"""Prepare a first paper and seed its defaults."""

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.papers import DEFAULT_PAPER_NAME, default_schedule, layout_preset
from app.core.schedule import compute_next_compose_at
from app.onboarding.catalog import STARTER_SOURCES
from app.repositories.profiles import Profile, ProfileRepository
from app.repositories.sources import SourceRepository
from app.services.onboarding_setup import follow_configured_defaults, select_first_composer
from app.services.papers import get_or_create_default
from app.services.sources import add_substack


async def prepare_first_paper(session: AsyncSession, *, user_id: uuid.UUID) -> Profile:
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

    profiles = ProfileRepository(session, user_id=user_id)
    profile = await profiles.first()
    if profile is None:
        profile = await get_or_create_default(session, user_id=user_id)
    elif account["onboarded_at"] is None:
        schedule = default_schedule(account["timezone"])
        # A default paper may have been created by the old stand-in before the
        # user reaches onboarding. Bring that unconfigured paper onto the preset.
        await session.execute(
            text(
                "UPDATE profiles SET name = :name, layout = CAST(:layout AS jsonb),"
                " schedule = CAST(:schedule AS jsonb), next_compose_at = :next"
                " WHERE id = :p AND user_id = :u"
            ),
            {
                "name": DEFAULT_PAPER_NAME,
                "layout": json.dumps(layout_preset("front_page")),
                "schedule": json.dumps(schedule),
                "next": compute_next_compose_at(schedule, datetime.now(UTC)),
                "p": profile.id,
                "u": user_id,
            },
        )

    await select_first_composer(session, user_id, profile.id, account["onboarded_at"])

    sources = SourceRepository(session, user_id=user_id)
    if account["onboarded_at"] is None and not await sources.ever_linked(profile.id):
        for source in STARTER_SOURCES:
            await add_substack(
                session,
                user_id=user_id,
                profile_id=profile.id,
                handle_or_url=source.publication_url,
                alias=source.alias,
                name=source.name,
            )
    if account["onboarded_at"] is None:
        await follow_configured_defaults(session, user_id=user_id, profile_id=profile.id)
    return profile
