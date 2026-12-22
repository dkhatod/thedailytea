"""Metadata-only suggested-source catalog and explicit suggestion follow."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.api.v1.source_shapes import AddSourceResponse
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.schemas.source_catalog import (
    SourceCatalogItem,
    SourceCatalogOut,
    SuggestionAddRequest,
)
from app.services.source_catalog import follow_suggestion, list_suggestions
from app.services.sources import verify_new_source

router = APIRouter(tags=["sources"], dependencies=[Depends(require_same_origin)])


@router.get("/source-catalog", response_model=SourceCatalogOut)
async def get_source_catalog(
    paper_id: uuid.UUID | None = Query(default=None),
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SourceCatalogOut:
    """Suggestions for explicit adds; metadata only, never content or follow config."""
    views = await list_suggestions(
        session,
        user_id=user.id,
        paper_id=paper_id,
        suggested_file=settings.suggested_sources_file,
    )
    return SourceCatalogOut(
        items=[
            SourceCatalogItem(
                id=view.id,
                name=view.name,
                description=view.description,
                topic=view.topic,
                url=view.url,
                plugin_id=view.plugin_id,
                type_label=view.type_label,
                added_to_paper=view.added_to_paper,
                source_id=view.source_id,
            )
            for view in views
        ]
    )


@router.post(
    "/source-catalog/{suggestion_id}/add",
    status_code=201,
    response_model=AddSourceResponse,
)
async def post_suggestion_add(
    suggestion_id: str,
    body: SuggestionAddRequest,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> AddSourceResponse:
    """Add one suggestion to the reader's paper through normal source validation."""
    result, plugin_id = await follow_suggestion(
        session,
        user_id=user.id,
        suggestion_id=suggestion_id,
        paper_id=body.profile_id,
        tags=body.tags,
        now=now,
        suggested_file=settings.suggested_sources_file,
    )
    await session.commit()
    checked = False
    if body.verify and result.needs_first_fetch:
        configured = plugin_id not in {"rss", "substack"}
        checked = await verify_new_source(
            session,
            user_id=user.id,
            source_id=result.source_id,
            now=now,
            allow_empty=configured,
            keep_when_down=configured,
            expected_updated_at=result.source_updated_at,
        )
    return AddSourceResponse(
        source_id=result.source_id,
        profile_id=result.profile_id,
        alias=result.alias,
        name=result.name,
        feed_url=result.feed_url,
        created=result.created,
        already_following=result.already_following,
        checked=checked,
    )
