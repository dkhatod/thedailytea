"""Page stored-reading metadata for the authenticated account."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.item_search import decode_cursor, encode_cursor
from app.repositories.item_search import ItemSearchRepository
from app.schemas.item_search import ItemSearchRequest, ItemSearchResponse, ItemSearchResult


async def search(
    session: AsyncSession, *, user_id: uuid.UUID, request: ItemSearchRequest
) -> ItemSearchResponse:
    cursor = (
        decode_cursor(request.cursor, user_id, request.query)
        if request.cursor is not None
        else None
    )
    rows = await ItemSearchRepository(session, user_id=user_id).search(
        terms=request.query.split(),
        limit=request.limit + 1,
        cursor=cursor,
        seen_only=request.seen_only,
    )
    page = rows[: request.limit]
    next_cursor = None
    if len(rows) > request.limit:
        last = page[-1]
        next_cursor = encode_cursor(user_id, request.query, last["created_at"], last["item_id"])
    return ItemSearchResponse(
        items=[ItemSearchResult.model_validate(dict(row)) for row in page], next_cursor=next_cursor
    )
