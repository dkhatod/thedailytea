"""The read-only why route: one frozen edition's decision ledger, scoped to its owner."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.http_caching import etag_body
from app.schemas.edition_why import EditionWhyResponse
from app.services.edition_why import read_edition_why

router = APIRouter(dependencies=[Depends(require_same_origin)])
_WHY_CACHE = "private, max-age=60"


class NotFoundError(AppError):
    """No such edition for this reader: unknown id or another reader's paper, both 404."""

    code = "not_found"
    http_status = 404

    def __init__(self) -> None:
        super().__init__("edition not found")


@router.get("/editions/{edition_id}/why", response_model=EditionWhyResponse)
async def get_edition_why(
    edition_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    """Project stored reasons and frozen metadata into reader words; write nothing."""
    body = await read_edition_why(session, user_id=user.id, edition_id=edition_id)
    if body is None:
        raise NotFoundError()
    return await etag_body(request, body.model_dump(mode="json"), _WHY_CACHE)
