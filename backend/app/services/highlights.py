"""Reading and writing a reader's marks (ADR-0014).

The only door the routes use. None of these commit: the caller owns the
transaction.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.highlights import Highlight, HighlightTextError
from app.repositories.highlights import HighlightRepository


def _reject_nul(*values: str | None) -> None:
    if any(value is not None and "\x00" in value for value in values):
        raise HighlightTextError()


async def list_highlights(
    session: AsyncSession, *, user_id: uuid.UUID, item_version_id: uuid.UUID
) -> list[Highlight]:
    return await HighlightRepository(session, user_id=user_id).list_for_version(item_version_id)


async def add_highlight(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    item_version_id: uuid.UUID,
    block_index: int,
    start_offset: int,
    end_offset: int,
    quote: str,
    colour: str,
    note: str | None,
    edition_id: uuid.UUID | None = None,
) -> tuple[Highlight, bool]:
    _reject_nul(quote, note)
    return await HighlightRepository(session, user_id=user_id).create(
        item_version_id=item_version_id,
        block_index=block_index,
        start_offset=start_offset,
        end_offset=end_offset,
        quote=quote,
        colour=colour,
        note=note,
        edition_id=edition_id,
    )


async def edit_highlight(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    highlight_id: uuid.UUID,
    colour: str | None,
    note: str | None,
) -> Highlight:
    _reject_nul(note)
    return await HighlightRepository(session, user_id=user_id).edit(
        highlight_id, colour=colour, note=note
    )


async def delete_highlight(
    session: AsyncSession, *, user_id: uuid.UUID, highlight_id: uuid.UUID
) -> None:
    await HighlightRepository(session, user_id=user_id).delete(highlight_id)
