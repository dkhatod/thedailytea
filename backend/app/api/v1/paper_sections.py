"""Paper sections, source routing and routing preview (docs/paper-sections.md).

- `GET /v1/profiles/{id}/sections` — style desks plus paper-owned sections, routes, graph.
- `PUT /v1/profiles/{id}/sections` — replace the whole configuration in one write; returns
  the saved configuration and a receipt of changes and Unfiled moves.
- `POST /v1/profiles/{id}/routing/preview` — dry-run a proposed configuration over the
  paper's real material with a deterministic forecast and why ladder; writes nothing.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.clock import NowDep
from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.curated.contracts.paper_sections import ROOMS, PaperSectionConfig, RoutingPreview
from app.schemas.paper_sections import (
    RouteOut,
    RoutingPreviewIn,
    SaveSectionsOut,
    SectionOut,
    SectionsOut,
)
from app.services.paper_errors import InvalidSectionConfigError
from app.services.paper_sections import (
    SectionsView,
    get_sections,
    preview_routing,
    save_sections,
)

router = APIRouter(
    prefix="/v1", tags=["paper sections"], dependencies=[Depends(require_same_origin)]
)


def _out(view: SectionsView) -> SectionsOut:
    config = view.config
    return SectionsOut(
        rooms=list(ROOMS),
        sections=[
            SectionOut(
                id=section.id,
                name=section.name,
                parent=section.parent,
                position=section.position,
                hidden=section.hidden,
                room=section.room,
                origin="style" if section.id in view.style_ids else "custom",
                intent=section.intent,
                mode=section.mode,
                constraints=section.constraints,
                priority=section.priority,
                cap=section.cap,
                fallback=section.fallback,
            )
            for section in config.sections
        ],
        routes=[
            RouteOut(
                source=route.source,
                source_id=view.source_ids.get(route.source),
                section=route.section,
                relation=route.relation,
            )
            for route in config.routes
        ],
        graph=config.graph,
    )


@router.get("/profiles/{profile_id}/sections", response_model=SectionsOut)
async def get_paper_sections(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SectionsOut:
    view = await get_sections(session, user_id=user.id, paper_id=profile_id)
    return _out(view)


@router.put("/profiles/{profile_id}/sections", response_model=SaveSectionsOut)
async def put_paper_sections(
    profile_id: uuid.UUID,
    body: PaperSectionConfig,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SaveSectionsOut:
    try:
        view, receipt = await save_sections(
            session, user_id=user.id, paper_id=profile_id, proposed=body
        )
    except (ValueError, ValidationError) as error:
        raise InvalidSectionConfigError() from error
    await session.commit()
    return SaveSectionsOut(sections=_out(view), receipt=receipt)


@router.post("/profiles/{profile_id}/routing/preview", response_model=RoutingPreview)
async def post_routing_preview(
    profile_id: uuid.UUID,
    body: RoutingPreviewIn,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> RoutingPreview:
    try:
        preview = await preview_routing(
            session,
            user_id=user.id,
            paper_id=profile_id,
            proposed=body.config,
            now=now,
            plugins_dir=settings.plugins_dir,
        )
    except (ValueError, ValidationError) as error:
        raise InvalidSectionConfigError() from error
    return preview
