"""Read state as the routes use it (ADR-0014, ADR-0096 amendment 1 §4). No function commits."""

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
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    item_id: uuid.UUID,
    generation: int | None = None,
    paper_generation: int | None = None,
) -> bool:
    return await ReadRepository(session, user_id=user_id).mark(
        edition_id, item_id, generation=generation, paper_generation=paper_generation
    )


async def mark_unread(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID, item_id: uuid.UUID
) -> bool:
    return await ReadRepository(session, user_id=user_id).unmark(edition_id, item_id)


async def record_act(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    item_id: uuid.UUID,
    opened: bool = False,
    seen: bool = False,
    passed: bool = False,
    depth_bp: int | None = None,
    dismissed: bool = False,
    generation: int | None = None,
    paper_generation: int | None = None,
) -> bool:
    """One act of the reader on one printed piece; False when it is not on their edition."""
    return await ReadRepository(session, user_id=user_id).record(
        edition_id,
        item_id,
        opened=opened,
        seen=seen,
        passed=passed,
        depth_bp=depth_bp,
        dismissed=dismissed,
        generation=generation,
        paper_generation=paper_generation,
    )


async def forget_opens(session: AsyncSession, *, user_id: uuid.UUID) -> None:
    """Forget what the reader opened. A page seen and a dismissal are not the reader's reading."""
    await ReadRepository(session, user_id=user_id).forget()
