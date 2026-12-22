"""Edition lookup by number: the open path without a list scan (read-path-1).

`findEdition` on the reader side paged `GET /v1/profiles/{id}/editions?limit=100` until the
number appeared: 1-5 requests, up to 100 summaries each. This route resolves the number,
its nearest older/newer neighbours and the sidebar's newest page in one HTTP call, scoped
to the caller (another reader's paper is 404, never 403).
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.http_caching import etag_body
from app.platform.errors import PROBLEM_JSON
from app.schemas.edition_lookup import EditionLookupResponse
from app.schemas.editions import EditionSummary
from app.services.edition_lookup import edition_by_number

router = APIRouter(tags=["editions"], dependencies=[Depends(require_same_origin)])

# The payload mixes the immutable by-number match with the *mutable* `recent` sidebar
# page (newest editions), so it must revalidate: one minute, private, never `immutable`.
_LOOKUP_CACHE = "private, max-age=60"
_LOOKUP_HEADERS = {
    "ETag": {"description": "Weak validator for the JSON body", "schema": {"type": "string"}},
    "Cache-Control": {"description": _LOOKUP_CACHE, "schema": {"type": "string"}},
    "Vary": {"description": "Accept-Encoding", "schema": {"type": "string"}},
}


def _problem_response(description: str) -> dict[str, object]:
    return {
        "description": description,
        "content": {PROBLEM_JSON: {"schema": {"$ref": "#/components/schemas/Problem"}}},
    }


class NotFoundError(AppError):
    """No such edition for this reader: unknown number, or another reader's paper."""

    code = "not_found"
    http_status = 404

    def __init__(self) -> None:
        super().__init__("edition not found")


def _summary(row: dict[str, Any]) -> EditionSummary:
    return EditionSummary(
        id=str(row["id"]),
        number=int(row["number"]),
        composed_at=row["composed_at"],
        status=str(row["status"]),
        item_count=int(row["item_count"]),
        cut_window_count=int(row["cut_window_count"]),
        cut_seen_count=int(row["cut_seen_count"]),
        cut_count=int(row["cut_count"]),
    )


@router.get(
    "/profiles/{profile_id}/editions/by-number/{number}",
    response_model=EditionLookupResponse,
    responses={
        200: {"headers": _LOOKUP_HEADERS},
        304: {"description": "Not Modified", "headers": _LOOKUP_HEADERS},
        401: _problem_response("Authentication is missing or invalid"),
        404: _problem_response("No such edition for this reader"),
        422: _problem_response("Invalid path or query parameter"),
    },
    openapi_extra={"security": [{"cookieAuth": []}]},
)
async def get_edition_by_number(
    profile_id: uuid.UUID,
    number: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
    limit: int = Query(default=100, ge=1, le=100),
) -> Response:
    found = await edition_by_number(
        session,
        profile_id=profile_id,
        user_id=user.id,
        number=number,
        recent_limit=limit,
    )
    if found is None:
        raise NotFoundError()
    body = EditionLookupResponse(
        edition=_summary(found["edition"]),
        previous=_summary(found["previous"]) if found["previous"] is not None else None,
        next=_summary(found["next"]) if found["next"] is not None else None,
        recent=[_summary(row) for row in found["recent"]],
        has_more=bool(found["has_more"]),
    )
    return await etag_body(request, body.model_dump(mode="json"), _LOOKUP_CACHE)
