"""Non-mutating source preview and provider-name lookup (docs/plugins.md §4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.schemas.source_preview import SourcePreviewOut, SourcePreviewRequest
from app.services.source_preview import (
    PreviewCache,
    load_api_plugins,
    preview_source,
)

router = APIRouter(prefix="/v1", tags=["sources"], dependencies=[Depends(require_same_origin)])


@router.post("/sources/preview", response_model=SourcePreviewOut)
async def post_source_preview(
    body: SourcePreviewRequest,
    request: Request,
    response: Response,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SourcePreviewOut:
    """Preview a URL or provider-name query; creates and stores nothing."""
    response.headers["Cache-Control"] = "private, no-store"
    settings = request.app.state.settings
    plugins = getattr(request.app.state, "preview_plugins", None)
    if plugins is None:
        plugins = load_api_plugins(settings)
        request.app.state.preview_plugins = plugins
    cache = getattr(request.app.state, "preview_cache", None)
    if cache is None:
        cache = PreviewCache()
        request.app.state.preview_cache = cache
    async with request.app.state.provider_http_factory() as http:
        return await preview_source(
            session,
            user_id=user.id,
            request=body,
            now=now,
            http=http,
            plugins=plugins,
            cache=cache,
            settings=settings,
            session_factory=request.app.state.session_factory,
        )
