"""The cut-out plate route (ADR-0125): one reader's item-scoped matte plate."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.api.v1.picture_http import CutoutNotFound
from app.core.auth.service import AuthenticatedUser
from app.services import cutouts
from app.services.picture_cache import CUTOUT_CACHE_CONTROL

router = APIRouter(tags=["cutouts"], dependencies=[Depends(require_same_origin)])


@router.get(
    "/items/{item_id}/cutout",
    response_class=Response,
    responses={
        200: {
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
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


__all__ = ["router"]
