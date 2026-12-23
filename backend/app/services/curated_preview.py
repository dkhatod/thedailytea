"""A curated paper's preview: the plan its run decided, its rows, and each desk's fill.

One endpoint, one engine (ADR-0088 am.09; ADR-0089 §1). A curated paper has no layout to
draft — the style and the day decide the paper — so its preview runs the same
`CuratedComposeService.run` a compose runs and answers with what that run decided. Nothing
is written: the run is reads-only.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from time import perf_counter
from typing import Any, cast

from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.curated.contracts.style import Style
from app.schemas.editions import EditionPreviewResponse, QuietSection, SectionFill
from app.services.clock import resolve_now
from app.services.compose import ComposeService
from app.services.paper_desks import followed_style
from app.services.preview_wire import LEGACY_ROW_FIELDS as LEGACY_ROW_FIELDS
from app.services.preview_wire import desks_filled, entries


class PreviewLayoutUnsupported(AppError):
    """A curated paper has no layout to draft, so a draft is refused however it reads."""

    code = "preview_layout_unsupported"
    http_status = 422


class PreviewDeskUnknown(AppError):
    """A question about one desk named a desk this paper does not print."""

    code = "preview_section_unknown"
    http_status = 422


def _refused(draft: object) -> None:
    if draft is not None:
        raise PreviewLayoutUnsupported("a curated paper is not drawn from a layout")


def _desk_unknown(style: Style, section: object) -> None:
    if not isinstance(section, str) or style.desk_row(section) is None:
        raise PreviewDeskUnknown("a curated preview's fullest question names a desk")


async def preview(
    *,
    session: AsyncSession,
    user: auth_service.AuthenticatedUser,
    profile_id: uuid.UUID,
    draft: object,
    mode: str,
    section: object,
    now: datetime | None = None,
) -> JSONResponse:
    """Answer a curated paper's preview, and write nothing."""
    _refused(draft)
    style = await followed_style(session, user_id=user.id, profile_id=profile_id)
    if mode == "fullest":
        _desk_unknown(style, section)
    started = perf_counter()
    composed = await ComposeService(session, user_id=user.id).plan(
        profile_id,
        now=resolve_now(now),
        trigger="preview",
        fullest=mode == "fullest",
        subject=section if isinstance(section, str) else None,
        followed=style,
    )
    ms = int((perf_counter() - started) * 1000)
    plans = composed.page_plans or {}
    frame_id = next(iter(plans), "")
    plan = plans.get(frame_id)
    fill, quiet = desks_filled(style, composed, plan) if plan is not None else ([], [])
    body = EditionPreviewResponse(
        id="",
        profile_id=str(profile_id),
        number=0,
        local_date=composed.local_date,
        composed_at=composed.composed_at,
        status="preview",
        frozen_layout=cast("dict[str, Any]", composed.frozen_layout),
        frozen_sources=cast("dict[str, Any]", composed.frozen_sources),
        cut_window_count=composed.window_cuts,
        cut_seen_count=composed.seen_cuts,
        items=await entries(session, user.id, composed),
        quiet_sections=cast("list[QuietSection]", quiet),
        notes=[],
        page_count=composed.page_count,
        geometry=cast("dict[str, Any]", composed.geometry),
        type_spec=cast("dict[str, Any]", composed.type_spec),
        composer_version=composed.composer_version,
        plan_index_rows=None,
        ms=ms,
        mode=mode,
        fill=cast("list[SectionFill]", fill),
        page_ceiling=composed.page_count,
        ceiling_cuts=composed.ceiling_cuts,
        page_plans={frame_id: plan} if plan is not None else None,
    )
    return JSONResponse(
        body.model_dump(mode="json", exclude={"items": {"__all__": LEGACY_ROW_FIELDS}}),
        headers={"Cache-Control": "no-store"},
    )
