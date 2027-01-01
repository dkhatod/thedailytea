from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_lookup import EditionLookupRepo


async def edition_by_number(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    number: int,
    recent_limit: int,
) -> dict[str, Any] | None:
    """One edition by number, its nearest neighbours and recent page; None when absent."""
    rows = await EditionLookupRepo(session).opening(
        profile_id=profile_id, user_id=user_id, number=number, recent_limit=recent_limit
    )
    match = next((row for row in rows if row["is_match"]), None)
    if match is None:
        return None
    previous = next((row for row in rows if row["is_previous"]), None)
    following = next((row for row in rows if row["is_next"]), None)
    recent = [dict(row) for row in rows if row["is_recent"]]
    return {
        "edition": dict(match),
        "previous": dict(previous) if previous is not None else None,
        "next": dict(following) if following is not None else None,
        "recent": recent,
        "has_more": len(recent) == recent_limit,
    }
