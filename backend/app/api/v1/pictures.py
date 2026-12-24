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
from app.api.v1.picture_errors import CutoutNotFound, PictureNotFound
from app.core.auth.service import AuthenticatedUser
from app.http_caching import bytes_response
from app.services import cutouts, pictures
from app.services.picture_cache import CUTOUT_CACHE_CONTROL, FORMAT, PICTURE_CACHE_CONTROL

# No prefix of its own: `api/v1/editions.py` includes this router under `/v1` (one place that
# owns the version prefix, and the application's router list does not grow for one route).
router = APIRouter(tags=["pictures"], dependencies=[Depends(require_same_origin)])


@router.get("/items/{item_id}/picture")
async def get_picture(
    item_id: uuid.UUID,
    url: Annotated[str, Query(min_length=1, max_length=2048)],
    width: Annotated[int, Query(ge=1, le=20_000)] = 960,
    if_none_match: Annotated[str | None, Header(alias="If-None-Match")] = None,
    session: AsyncSession = Depends(get_session),
    user: AuthenticatedUser = Depends(require_user),
) -> Response:
    """One picture at one width, or 404 with no detail about why.

    Any width is accepted and snapped (`pictures.snap_width`): a phone that asks for 5000 px
    wants the largest width the paper draws, not a 422.
    """
    try:
        body = await pictures.served_for(
            session, user_id=user.id, item_id=item_id, url=url, width=width
        )
    except (LookupError, pictures.PictureUnavailable):
        raise PictureNotFound("picture") from None
    return bytes_response(
        body,
        media_type=f"image/{FORMAT}",
        cache_control=PICTURE_CACHE_CONTROL,
        if_none_match=if_none_match,
    )


@router.get("/items/{item_id}/cutout")
async def get_cutout(
    item_id: uuid.UUID,
    url: Annotated[str, Query(min_length=1, max_length=2048)],
    session: AsyncSession = Depends(get_session),
    user: AuthenticatedUser = Depends(require_user),
) -> Response:
    """One picture's matte plate, or 404 with no detail about why (ADR-0125).

    The plan states the plate as `/cutouts/<digest>.webp`; the bytes are served only when the
    caller owns the item, the plate's sidecar recomputes to that digest, and the sidecar names a
    source that is exactly one of this item's stored pictures. GET never runs inference.
    """
    try:
        body = await cutouts.served_for(session, user_id=user.id, item_id=item_id, name=url)
    except cutouts.CutoutUnavailable:
        raise CutoutNotFound("cutout") from None
    return Response(
        content=body,
        media_type="image/webp",
        headers={"Cache-Control": CUTOUT_CACHE_CONTROL},
    )
