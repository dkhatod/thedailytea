"""Resolve a reader edition without traversing archive pages."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.api.v1.editions import _LIST_CACHE, NotFoundError, _etag_body, _own_profile_id
from app.core.auth import service as auth_service
from app.schemas.editions import EditionSummary
from app.services.edition_lookup import edition_by_number

router = APIRouter(prefix="/v1", dependencies=[Depends(require_same_origin)])


@router.get("/profiles/{profile_id}/editions/by-number/{number}", response_model=EditionSummary)
async def get_edition_by_number(
    profile_id: uuid.UUID,
    number: int,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
    neighbour: Literal["older", "newer"] | None = Query(default=None),
) -> JSONResponse:
    await _own_profile_id(session, user.id, profile_id)
    row = await edition_by_number(
        session, profile_id=profile_id, user_id=user.id, number=number, neighbour=neighbour
    )
    if row is None:
        raise NotFoundError("edition")
    body = EditionSummary(
        id=str(row["id"]), number=row["number"], composed_at=row["composed_at"],
        status=row["status"], item_count=int(row["item_count"]),
        cut_window_count=row["cut_window_count"], cut_seen_count=row["cut_seen_count"],
        cut_count=int(row["cut_count"]),
    )
    return await _etag_body(body.model_dump(mode="json"), _LIST_CACHE)
