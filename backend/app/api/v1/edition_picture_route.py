"""The edition-bound picture route: one stored recompressed rendition, owner-scoped.

A printed picture kept with its edition is served only through its digest and only to the
edition's owner. Foreign and unknown editions are the same 404; a missing or corrupt stored
byte is a 404, never a source refetch.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.api.v1.picture_http import PictureNotFound, bytes_response
from app.core.auth.service import AuthenticatedUser
from app.services import edition_pictures

router = APIRouter(tags=["pictures"], dependencies=[Depends(require_same_origin)])


@router.get(
    "/editions/{edition_id}/pictures/{digest}",
    response_class=Response,
    responses={
        200: {
            "content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def get_edition_picture(
    edition_id: uuid.UUID,
    digest: str,
    if_none_match: Annotated[str | None, Header(alias="If-None-Match")] = None,
    session: AsyncSession = Depends(get_session),
    user: AuthenticatedUser = Depends(require_user),
) -> Response:
    """One stored picture of a reader's own edition, or 404 with no detail about why."""
    try:
        body = await edition_pictures.served_for(
            session, user_id=user.id, edition_id=edition_id, name=digest
        )
    except edition_pictures.EditionPictureUnavailable:
        raise PictureNotFound("picture") from None
    return bytes_response(
        body,
        media_type=edition_pictures.MEDIA_TYPE,
        cache_control=edition_pictures.RENDITION_CACHE_CONTROL,
        if_none_match=if_none_match,
    )


__all__ = ["router"]
