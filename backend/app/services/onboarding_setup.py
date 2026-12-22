"""First-paper setup decisions shared by the onboarding entry points."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.onboarding_errors import OnboardingSourcesRequiredError
from app.services.papers import list_paper_sources


async def require_linked_source(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> None:
    """Refuse a first edition until the paper follows at least one source."""
    if not await list_paper_sources(session, user_id=user_id, profile_id=profile_id):
        raise OnboardingSourcesRequiredError()
