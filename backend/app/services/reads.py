"""Read state as the routes use it (ADR-0014). No function commits."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.reads import ReadRepository


async def list_reads(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> list[uuid.UUID] | None:
    """The read item ids, or None when the edition is not this reader's."""
    repository = ReadRepository(session, user_id=user_id)
    if not await repository.edition_exists(edition_id):
        return None
    return await repository.list_for_edition(edition_id)


async def mark_read(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID, item_id: uuid.UUID
) -> bool:
    return await ReadRepository(session, user_id=user_id).mark(edition_id, item_id)


async def mark_unread(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID, item_id: uuid.UUID
) -> bool:
    return await ReadRepository(session, user_id=user_id).unmark(edition_id, item_id)
