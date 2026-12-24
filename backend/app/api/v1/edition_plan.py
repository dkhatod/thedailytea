"""The reader's page-plan routes: projected, split per page, precompressed (ADR-0197).

Included into `api/v1/editions.py`'s `/v1` router (like `pictures.py`), so the version
prefix stays owned in one place:

- `GET /editions/{id}/plan?frame=[&page=]` answers the projected plan in the API
  envelope: gzip-9 bytes with `Content-Encoding: gzip` when the client accepts gzip, or
  canonical JSON otherwise. The canonical page-plan bytes come from the stored
  manifest-bound wire row (bounded inflate, plan-only manifests fall back to the verified
  stored plan) and the envelope is spliced around them without re-serializing. Each coding
  carries its own strong ETag over the exact bytes sent, `Vary: Accept-Encoding`, a
  one-year private immutable cache and a bodiless 304 on a matching `If-None-Match`
  (tag, list or `*`, compared weakly).
- `GET /editions/{id}/plan/wire?frame=[&page=][&encoding=gzip|identity]` answers the
  `page_plan` document alone for the SvelteKit plan route: the gzip-9 bytes stored at
  publish (default, `application/gzip` so the app's gzip middleware leaves them untouched)
  or canonical JSON inflated from the same manifest-bound wire row, named in
  `X-Plan-Encoding` so the route can set `Content-Encoding` itself (Node fetch decodes a
  gzip body but keeps the header). The route asks with `Accept-Encoding: identity` so the
  internal hop never re-compresses the stored artifact.

Ownership resolves first: another reader's edition answers 404. An owned edition whose
stored manifest, shipped assets, renderer contract or requested plan/wire slice is missing
or corrupt answers a typed 503; nothing is composed per request.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.api.v1.edition_bundle import router as edition_bundle_router
from app.api.v1.edition_verify import router as edition_verify_router
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.http_caching import accepts_gzip, if_none_match_matches
from app.schemas.page_plans import ReaderEditionPlanResponse
from app.services.edition_artifacts import (
    open_edition,
    verified_identity_plan,
    verified_plan_envelope,
    verified_wire,
)
from app.services.reader_plan import etag_for, gzip_bytes

router = APIRouter(dependencies=[Depends(require_same_origin)])
router.include_router(edition_verify_router)
router.include_router(edition_bundle_router)

_PLAN_CACHE = "private, max-age=31536000, immutable"


class PlanNotFound(AppError):
    """No plan, frame or page *for this reader*: the same 404 an unknown resource gets."""

    code = "not_found"
    http_status = 404

    def __init__(self, resource: str = "page plan") -> None:
        super().__init__(f"{resource} not found")
        self.resource = resource


def _plan_slice_response(
    request: Request,
    body: bytes,
    etag: str,
    media_type: str,
    extra: Mapping[str, str] | None = None,
    content_encoding: str | None = None,
) -> Response:
    """One plan representation: strong ETag of the exact bytes, Vary, immutable cache, 304."""
    headers = {
        "ETag": etag,
        "Cache-Control": _PLAN_CACHE,
        "Vary": "Accept-Encoding",
        **(extra or {}),
    }
    if if_none_match_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    if content_encoding is not None:
        headers["Content-Encoding"] = content_encoding
    return Response(content=body, media_type=media_type, headers=headers)


@router.get(
    "/editions/{edition_id}/plan",
    response_model=ReaderEditionPlanResponse,
)
async def get_edition_plan(
    edition_id: uuid.UUID,
    request: Request,
    frame: str = Query(default="a4"),
    page: int | None = Query(default=None, ge=1),
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    """One slice of a curated edition's reader page plan (ADR-0089 §6, ADR-0197)."""
    opened = await open_edition(session, user_id=user.id, edition_id=edition_id)
    if opened is None:
        raise PlanNotFound()
    answer = await verified_plan_envelope(
        session, opened, edition_id=edition_id, frame_id=frame, page=page
    )
    if answer is None:
        raise PlanNotFound()
    body, etag = answer
    if accepts_gzip(request.headers.get("accept-encoding")):
        sent = gzip_bytes(body)
        return _plan_slice_response(
            request,
            sent,
            etag_for(sent),
            "application/json; charset=utf-8",
            content_encoding="gzip",
        )
    return _plan_slice_response(request, body, etag, "application/json; charset=utf-8")


@router.get(
    "/editions/{edition_id}/plan/wire",
    response_class=Response,
    responses={
        200: {
            "description": "The page_plan document as precompressed gzip bytes or canonical JSON.",
            "content": {
                "application/gzip": {"schema": {"type": "string", "format": "binary"}},
                "application/json": {"schema": {"type": "object"}},
            },
        }
    },
)
async def get_edition_plan_wire(
    edition_id: uuid.UUID,
    request: Request,
    frame: str = Query(default="a4"),
    page: int | None = Query(default=None, ge=1),
    encoding: Literal["gzip", "identity"] = Query(default="gzip"),
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    """The reader's wire slice, precompressed at publish (ADR-0197)."""
    opened = await open_edition(session, user_id=user.id, edition_id=edition_id)
    if opened is None:
        raise PlanNotFound()
    extra = {"X-Plan-Encoding": encoding}
    if encoding == "gzip":
        wire = await verified_wire(
            session,
            opened,
            frame_id=frame,
            page_n=0 if page is None else page,
        )
        if wire is None:
            raise PlanNotFound()
        return _plan_slice_response(request, wire[0], wire[1], "application/gzip", extra)
    answer = await verified_identity_plan(session, opened, frame_id=frame, page=page)
    if answer is None:
        raise PlanNotFound()
    return _plan_slice_response(
        request, answer[0], answer[1], "application/json; charset=utf-8", extra
    )
