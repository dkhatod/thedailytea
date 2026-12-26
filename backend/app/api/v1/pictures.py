"""The picture route (ADR-0090 §2, §4): one resized picture, for one reader's own item.

`GET /v1/items/{item_id}/picture?url=<encoded>&width=<n>` answers `image/webp`.

The item is the scope and the proof at once: the route serves the picture only when the caller
owns the item and the url is in its stored payload. Another reader's item, an url nobody stored,
a refused destination and an undecodable file are all 404 — never 403, never a 500 with a stack
in it. FastAPI stays internal: SvelteKit calls this with the session cookie and streams the body
on (`frontend/src/routes/api/pictures/...`).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.api.v1.picture_cutout_route import router as cutout_router
from app.api.v1.picture_http import PictureNotFound, bytes_response
from app.core.auth.service import AuthenticatedUser
from app.services import pictures
from app.services.picture_cache import FORMAT, PICTURE_CACHE_CONTROL

# No prefix of its own: `api/v1/editions.py` includes this router under `/v1` (one place that
# owns the version prefix, and the application's router list does not grow for one route).
router = APIRouter(tags=["pictures"], dependencies=[Depends(require_same_origin)])
router.include_router(cutout_router)


@router.get(
    "/items/{item_id}/picture",
    response_class=Response,
    responses={
        200: {
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def get_picture(
    item_id: uuid.UUID,
    url: Annotated[str, Query(min_length=1, max_length=2048)],
    width: Annotated[int, Query(ge=1, le=20_000)] = 960,
    digest: Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")] = None,
    transform: Annotated[str | None, Query(max_length=64)] = None,
    artifact: Annotated[str | None, Query(max_length=64)] = None,
    if_none_match: Annotated[str | None, Header(alias="If-None-Match")] = None,
    session: AsyncSession = Depends(get_session),
    user: AuthenticatedUser = Depends(require_user),
) -> Response:
    """One picture at one width, or 404 with no detail about why.

    Any width is accepted and snapped (`pictures.snap_width`): a phone that asks for 5000 px
    wants the largest width the paper draws, not a 422. A bound `digest` refuses changed source
    bytes.
    """
    try:
        body = await pictures.served_for(
            session,
            user_id=user.id,
            item_id=item_id,
            url=url,
            width=width,
            transform=transform,
            artifact_digest=artifact,
            expected_digest=digest,
        )
    except (LookupError, pictures.PictureUnavailable):
        raise PictureNotFound("picture") from None
    return bytes_response(
        body,
        media_type=f"image/{FORMAT}",
        cache_control=PICTURE_CACHE_CONTROL,
        if_none_match=if_none_match,
    )
