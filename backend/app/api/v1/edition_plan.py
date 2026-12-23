"""The reader's page-plan routes: projected, split per page, precompressed (ADR-0197).

Included into `api/v1/editions.py`'s `/v1` router (like `pictures.py`), so the version
prefix stays owned in one place:

- `GET /editions/{id}/plan?frame=[&page=]` answers the projected plan in the API
  envelope: gzip-9 bytes with `Content-Encoding: gzip` when the client accepts gzip, or
  canonical JSON otherwise. Each coding carries its own strong ETag over the exact bytes
  sent, `Vary: Accept-Encoding`, a one-year private immutable cache and a bodiless 304 on
  a matching `If-None-Match` (tag, list or `*`, compared weakly).
- `GET /editions/{id}/plan/wire?frame=[&page=][&encoding=br|gzip|identity]` answers the
  `page_plan` document alone for the SvelteKit plan route: the brotli-11 bytes stored at
  publish (default, `application/octet-stream` so the app's gzip middleware leaves them
  untouched), gzip-9 bytes built for legacy clients, or canonical JSON, named in
  `X-Plan-Encoding` so the route can set `Content-Encoding` itself (Node fetch decodes a
  compressed body but keeps the header). The route asks with `Accept-Encoding: identity` so
  the internal hop never re-compresses the stored artifact.

The stored plan row stays the judge/critic view (`app.services.edition_plans.page_plan`);
the reader never fetches it. Nothing is composed or compressed per request here.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.core.storage_codec import unpack_bytes
from app.http_caching import accepts_gzip, if_none_match_matches
from app.schemas.page_plans import ReaderEditionPlanResponse
from app.services.edition_plans import reader_page_plan, reader_plan_wire
from app.services.edition_readable import readable_edition
from app.services.reader_plan import etag_for, gzip_bytes, json_bytes

# No prefix or tag of its own: `api/v1/editions.py` includes this router under `/v1`
# with the `editions` tag, so repeating it here emitted `["editions", "editions"]`.
router = APIRouter(dependencies=[Depends(require_same_origin)])

#: The page plan is frozen with its edition: a year, private, never revalidated by URL change.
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
    """One plan representation: strong ETag of the exact bytes, Vary, immutable cache, 304.

    The validator rule is one: a strong ETag naming the exact bytes of this coding (RFC
    9110 §8.8.3.3), so the gzip and identity tags differ. `If-None-Match` compares weakly
    over a tag, a list or `*` (RFC 9110 §13.1.2); a matching conditional is a bodiless 304
    that keeps ETag, Cache-Control and Vary.
    """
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
    """One slice of a curated edition's reader page plan (ADR-0089 §6, ADR-0197).

    The wire is the reader's projection (`app.services.reader_plan`): only the fields
    `frontend/src/lib/curated/page-plan.ts` declares, never the ledger, findings, score
    or fit records — those stay on the stored row for the judge/critic view. `page`
    answers one page of the plan (`1..page_count`); without it the whole projected plan
    is answered. The plan row is the artifact, so the read is the scope: another reader's
    edition has no plan and answers 404, exactly as an unknown frame or page does.
    Nothing is composed here; the plan was frozen with its edition.
    """
    if not await readable_edition(session, user_id=user.id, edition_id=edition_id):
        raise PlanNotFound()
    answer = await reader_page_plan(
        session, user_id=user.id, edition_id=edition_id, frame_id=frame, page=page
    )
    if answer is None:
        raise PlanNotFound()
    sliced, _, _ = answer
    envelope = {
        "edition_id": str(edition_id),
        "frame_id": frame,
        "schema_version": str(sliced.get("schema_version", "")),
        "page_plan": sliced,
    }
    body = json_bytes(envelope)
    if accepts_gzip(request.headers.get("accept-encoding")):
        sent = gzip_bytes(body)
        return _plan_slice_response(
            request,
            sent,
            etag_for(sent),
            "application/json; charset=utf-8",
            content_encoding="gzip",
        )
    return _plan_slice_response(request, body, etag_for(body), "application/json; charset=utf-8")


@router.get(
    "/editions/{edition_id}/plan/wire",
    response_class=Response,
    responses={
        200: {
            "description": "The page_plan document as precompressed wire bytes or canonical JSON.",
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}},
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
    encoding: Literal["br", "gzip", "identity"] = Query(default="br"),
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    """The reader's wire slice, precompressed at publish (ADR-0197).

    This is the internal hop the SvelteKit plan route reads. The body is the
    `page_plan` document alone (the browser never sees the API envelope): brotli-11 bytes
    stored at publish by `edition_publish.write_edition` (`encoding=br`, the default),
    gzip-9 bytes for a legacy client, or the canonical JSON bytes (`encoding=identity`),
    each with its own strong ETag, a one-year private immutable cache and a 304 on a
    matching `If-None-Match`.
    """
    if not await readable_edition(session, user_id=user.id, edition_id=edition_id):
        raise PlanNotFound()
    extra = {"X-Plan-Encoding": encoding}
    if encoding in ("br", "gzip"):
        wire = await reader_plan_wire(
            session, user_id=user.id, edition_id=edition_id, frame_id=frame, page=page
        )
        if wire is None:
            raise PlanNotFound()
        if encoding == "br":
            return _plan_slice_response(
                request, wire.body, wire.etag, "application/octet-stream", extra
            )
        packed = gzip_bytes(unpack_bytes(wire.body))
        return _plan_slice_response(request, packed, etag_for(packed), "application/gzip", extra)
    answer = await reader_page_plan(
        session, user_id=user.id, edition_id=edition_id, frame_id=frame, page=page
    )
    if answer is None:
        raise PlanNotFound()
    _, body, etag = answer
    return _plan_slice_response(request, body, etag, "application/json; charset=utf-8", extra)
