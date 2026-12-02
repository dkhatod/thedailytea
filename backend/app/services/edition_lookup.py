"""Resolve an owned edition by number for its reader URL."""

import uuid

from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_summaries import edition_by_number as query_by_number


async def edition_by_number(
    session: AsyncSession, *, profile_id: uuid.UUID, user_id: uuid.UUID,
    number: int, neighbour: str | None,
) -> RowMapping | None:
    return await query_by_number(
        session, profile_id=profile_id, user_id=user_id, number=number, neighbour=neighbour
    )
