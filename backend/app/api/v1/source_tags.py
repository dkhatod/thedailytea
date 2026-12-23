"""The route that replaces one source's channels."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session
from app.api.v1.source_shapes import SetTagsRequest, SourceTagsOut
from app.core.auth.service import AuthenticatedUser
from app.services.source_channels import set_source_channels

router = APIRouter()


@router.put("/sources/{source_id}/tags", response_model=SourceTagsOut)
async def put_source_tags(
    source_id: uuid.UUID,
    body: SetTagsRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SourceTagsOut:
    """Replace one source's channels (`feed.tags` matches them).

    A channel is a reader-named tag: `Tech` and `tech` are one channel, and a
    section written either way routes to the source. Another user's source is
    404, never 403.
    """
    tags = await set_source_channels(session, user_id=user.id, source_id=source_id, tags=body.tags)
    await session.commit()
    return SourceTagsOut(source_id=source_id, channels=tags)
