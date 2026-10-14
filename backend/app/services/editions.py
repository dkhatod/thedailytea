"""Edition reads for the API (docs/auth-and-api.md §4; TASK-DK0003 review).

The API layer reaches persistence only through services (import-linter
contract: "Entry points do not touch repositories or models"). This module
is that hop for the editions list; the compose engine has its own service
(`app.services.compose`).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.editions import EditionReadRepo


async def list_editions(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    limit: int,
    cursor: tuple[datetime, uuid.UUID] | None,
) -> list[RowMapping]:
    """One page of the caller's editions, newest first (keyset cursor)."""
    return await EditionReadRepo(session).list_for_profile(
        profile_id=profile_id,
        user_id=user_id,
        limit=limit,
        cursor=cursor,
    )
