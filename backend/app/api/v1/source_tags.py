"""The routes that set and bulk-assign a source's channels."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1.source_shapes import (
    AssignTagsRequest,
    AssignTagsResponse,
    SetTagsRequest,
    SourceTagsOut,
)
from app.core.auth.service import AuthenticatedUser
from app.services.source_channels import assign_channels, set_source_channels

router = APIRouter(tags=["sources"], dependencies=[Depends(require_same_origin)])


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


@router.put("/sources/tags", response_model=AssignTagsResponse)
async def put_tags_bulk(
    body: AssignTagsRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AssignTagsResponse:
    """Add or remove one channel across many sources, in one request.

    At 10,000 sources a per-source decision is unusable, so naming a channel
    once and assigning it in bulk is the scale path. All-or-nothing: one
    source the user cannot see makes the whole request 404.
    """
    updated = await assign_channels(
        session,
        user_id=user.id,
        source_ids=body.source_ids,
        add=body.add,
        remove=body.remove,
    )
    await session.commit()
    return AssignTagsResponse(updated=updated)
