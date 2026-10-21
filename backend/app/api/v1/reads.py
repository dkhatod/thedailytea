"""Read state routes (docs/auth-and-api.md §4, reader-rebuild-design.md Persistence, ADR-0014).

`GET /v1/editions/{id}/reads` lists what the reader has read of that edition;
`POST` marks one item; `DELETE` marks it unread. Another reader's edition is 404,
and an item that is not on the edition cannot be marked: the insert selects from
`edition_items`, so the check and the write are one statement.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.schemas.reads import ReadMarkPayload, ReadSetPayload
from app.services.reads import (
    list_reads as read_state_of,
)
from app.services.reads import (
    mark_read as mark_item_read,
)
from app.services.reads import (
    mark_unread as mark_item_unread,
)

router = APIRouter(prefix="/v1", tags=["reads"], dependencies=[Depends(require_same_origin)])


class NotFoundError(AppError):
    """No row, or no row for this reader — deliberately the same answer."""

    code = "not_found"
    http_status = 404

    def __init__(self) -> None:
        super().__init__("not found")


@router.get("/editions/{edition_id}/reads", response_model=ReadSetPayload)
async def list_reads(
    edition_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ReadSetPayload:
    request.state.audit_user = str(user.id)
    items = await read_state_of(session, user_id=user.id, edition_id=edition_id)
    if items is None:
        raise NotFoundError()
    return ReadSetPayload(items=items)


@router.post("/editions/{edition_id}/reads", status_code=204)
async def mark_read(
    edition_id: uuid.UUID,
    payload: ReadMarkPayload,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    marked = await mark_item_read(
        session, user_id=user.id, edition_id=edition_id, item_id=payload.item_id
    )
    if not marked:
        raise NotFoundError()
    await session.commit()


@router.delete("/editions/{edition_id}/reads/{item_id}", status_code=204)
async def mark_unread(
    edition_id: uuid.UUID,
    item_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    unmarked = await mark_item_unread(
        session, user_id=user.id, edition_id=edition_id, item_id=item_id
    )
    if not unmarked:
        raise NotFoundError()
    await session.commit()
