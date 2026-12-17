"""The by-number edition lookup for the open path (read-path-1)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_lookup import EditionLookupRepo
from app.services.editions import list_editions


async def edition_by_number(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    number: int,
    recent_limit: int,
) -> dict[str, Any] | None:
    """The edition with that number, its neighbours, and the newest sidebar page.

    `None` means the paper has no such edition for this reader (unknown number, or a
    paper that belongs to someone else — both answer 404).
    """
    repo = EditionLookupRepo(session)
    match = await repo.by_number(profile_id=profile_id, user_id=user_id, number=number)
    if match is None:
        return None
    previous_number = match["previous_number"]
    next_number = match["next_number"]
    neighbours = await repo.neighbours(
        profile_id=profile_id,
        user_id=user_id,
        previous=int(previous_number) if previous_number is not None else None,
        next=int(next_number) if next_number is not None else None,
    )
    recent = await list_editions(
        session,
        profile_id=profile_id,
        user_id=user_id,
        limit=recent_limit,
        cursor=None,
    )
    return {
        "edition": dict(match),
        "previous": dict(neighbours[int(previous_number)]) if previous_number is not None else None,
        "next": dict(neighbours[int(next_number)]) if next_number is not None else None,
        "recent": [dict(row) for row in recent],
        "has_more": len(recent) == recent_limit,
    }
