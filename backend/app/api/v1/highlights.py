"""Marks in the margin (docs/reader-rebuild-design.md (Stories and annotations); ADR-0014).

A highlight belongs to the reader who made it. There is no user id in any path,
so no request can name someone else's mark, and another reader's id answers 404
rather than 403 (`docs/auth-and-api.md`).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.schemas.highlights import (
    HighlightCreate,
    HighlightList,
    HighlightOut,
    HighlightPatch,
)
from app.services import highlights as highlight_service

router = APIRouter(prefix="/v1", tags=["highlights"], dependencies=[Depends(require_same_origin)])


@router.get("/items/{item_version_id}/highlights", response_model=HighlightList)
async def list_highlights(
    item_version_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> HighlightList:
    request.state.audit_user = str(user.id)
    rows = await highlight_service.list_highlights(
        session, user_id=user.id, item_version_id=item_version_id
    )
    return HighlightList(items=[HighlightOut.from_row(row) for row in rows])


@router.post("/highlights", response_model=HighlightOut)
async def create_highlight(
    payload: HighlightCreate,
    request: Request,
    response: Response,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> HighlightOut:
    request.state.audit_user = str(user.id)
    row, created = await highlight_service.add_highlight(
        session,
        user_id=user.id,
        item_version_id=payload.item_version_id,
        block_index=payload.block_index,
        start_offset=payload.start_offset,
        end_offset=payload.end_offset,
        quote=payload.quote,
        colour=payload.colour,
        note=payload.note,
        edition_id=payload.edition_id,
    )
    await session.commit()
    # 201 when this call made the mark, 200 when the reader already had it: a
    # selection that fires twice must not look like a failure.
    response.status_code = 201 if created else 200
    return HighlightOut.from_row(row)


@router.patch("/highlights/{highlight_id}", response_model=HighlightOut)
async def edit_highlight(
    highlight_id: uuid.UUID,
    payload: HighlightPatch,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> HighlightOut:
    request.state.audit_user = str(user.id)
    row = await highlight_service.edit_highlight(
        session,
        user_id=user.id,
        highlight_id=highlight_id,
        colour=payload.colour,
        note=payload.note,
    )
    await session.commit()
    return HighlightOut.from_row(row)


@router.delete("/highlights/{highlight_id}", status_code=204)
async def delete_highlight(
    highlight_id: uuid.UUID,
    request: Request,
    user: auth_service.AuthenticatedUser = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    request.state.audit_user = str(user.id)
    await highlight_service.delete_highlight(session, user_id=user.id, highlight_id=highlight_id)
    await session.commit()
