"""Papers: the reader's live papers, one owned paper, and one paper's sources.

Creation — the default-paper stand-in and `create_paper` — lives in
`app.services.paper_creation` and is re-exported here, so the routes keep one
address and stay indifferent to which half a call belongs to.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.profiles import Profile, ProfileRepository
from app.repositories.sources import LinkedSource, SourceRepository
from app.services.paper_creation import PaperCreateError as PaperCreateError
from app.services.paper_creation import create_paper as create_paper
from app.services.paper_creation import get_or_create_default as get_or_create_default


async def list_papers(session: AsyncSession, *, user_id: uuid.UUID) -> list[Profile]:
    """The reader's live papers, oldest first."""
    return await ProfileRepository(session, user_id=user_id).list_live()


async def get_paper(session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID) -> Profile:
    """Return an owned paper; another user's paper is not found."""
    return await ProfileRepository(session, user_id=user_id).get(profile_id)


async def list_paper_sources(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> list[LinkedSource]:
    """The paper's sources with health and latest run. 404 if not theirs."""
    await ProfileRepository(session, user_id=user_id).get(profile_id)
    return await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)
