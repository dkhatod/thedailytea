"""Owner-scoped read-only replay receipt route for one stored edition."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.http_caching import etag_body
from app.schemas.edition_replay import EditionReplayResponse
from app.services.edition_replay import replay_edition

router = APIRouter(dependencies=[Depends(require_same_origin)])

_RENDER_CACHE = "private, max-age=60"
_RECIPE_CACHE = "private, no-store"


class ReplayNotFound(AppError):
    code = "not_found"
    http_status = 404


@router.get("/editions/{edition_id}/replay", response_model=EditionReplayResponse)
async def get_edition_replay(
    edition_id: uuid.UUID,
    request: Request,
    level: Literal["render", "recipe"] = Query(default="render"),
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    receipt = await replay_edition(session, user_id=user.id, edition_id=edition_id, level=level)
    if receipt is None:
        raise ReplayNotFound()
    body = receipt.model_dump(mode="json")
    if level == "render":
        return await etag_body(request, body, _RENDER_CACHE)
    return JSONResponse(body, headers={"Cache-Control": _RECIPE_CACHE})


__all__ = ["router"]
