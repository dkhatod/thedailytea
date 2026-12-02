"""Small first-paper setup decisions shared by the onboarding entry points."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.onboarding.catalog import STARTER_SOURCES, StarterSource


def starter_catalog() -> tuple[StarterSource, ...]:
    """Return the immutable catalog entries used for the onboarding preview."""
    return STARTER_SOURCES


async def select_first_composer(
    session: AsyncSession, user_id: uuid.UUID, profile_id: uuid.UUID, onboarded_at: object
) -> None:
    """Use curated for first-paper setup without changing existing readers."""
    if onboarded_at is None:
        await session.execute(
            text("UPDATE profiles SET composer = 'curated' WHERE id = :p AND user_id = :u"),
            {"p": profile_id, "u": user_id},
        )
