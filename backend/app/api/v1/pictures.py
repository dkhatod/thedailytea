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

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth.service import AuthenticatedUser
from app.repositories.errors import NotFoundError
from app.repositories.pictures import PictureScopeRepo
from app.services import pictures

# No prefix of its own: `api/v1/editions.py` includes this router under `/v1` (one place that
# owns the version prefix, and the application's router list does not grow for one route).
router = APIRouter(tags=["pictures"], dependencies=[Depends(require_same_origin)])


def _cache() -> pictures.Cache:
    """The disk cache the pictures live in: one directory, configurable, disposable."""
    import os
    from pathlib import Path

    root = os.environ.get("PICTURE_CACHE_DIR") or ".cache/pictures"
    cap = int(os.environ.get("PICTURE_CACHE_MAX_BYTES") or pictures.DEFAULT_MAX_BYTES)
    return pictures.Cache.at(Path(root), max_bytes=cap)


@router.get("/items/{item_id}/picture")
async def get_picture(
    item_id: uuid.UUID,
    url: Annotated[str, Query(min_length=1, max_length=2048)],
    width: Annotated[int, Query(ge=1, le=20_000)] = 960,
    session: AsyncSession = Depends(get_session),
    user: AuthenticatedUser = Depends(require_user),
) -> Response:
    """One picture at one width, or 404 with no detail about why.

    Any width is accepted and snapped (`pictures.snap_width`): a phone that asks for 5000 px
    wants the largest width the paper draws, not a 422.
    """
    try:
        body = await pictures.served(
            cache=_cache(),
            scope=PictureScopeRepo(session, user_id=user.id),
            item_id=item_id,
            url=url,
            width=width,
        )
    except (LookupError, pictures.PictureUnavailable):
        raise NotFoundError("picture") from None
    return Response(
        content=body,
        media_type=f"image/{pictures.FORMAT}",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )
