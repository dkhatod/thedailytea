"""Paper sections, source routing and routing preview (docs/paper-sections.md).

- `GET /v1/papers/{paper_id}/sections` — style desks plus paper-owned sections, routes, graph.
- `PUT /v1/papers/{paper_id}/sections` — replace the whole configuration in one write; returns
  the saved configuration and a receipt of changes and Unfiled moves.
- `POST /v1/papers/{paper_id}/routing/preview` — dry-run a proposed configuration over the
  paper's real material with a deterministic forecast and why ladder; writes nothing.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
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
    SectionPublishOut,
    SectionsOut,
)
from app.services.paper_errors import InvalidSectionConfigError
from app.services.paper_sections import (
    SectionsView,
    get_sections,
    preview_routing,
    save_sections,
)
from app.services.section_publication import publish_section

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


@router.get("/papers/{paper_id}/sections", response_model=SectionsOut)
async def get_paper_sections(
    paper_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SectionsOut:
    view = await get_sections(session, user_id=user.id, paper_id=paper_id)
    return _out(view)


@router.put("/papers/{paper_id}/sections", response_model=SaveSectionsOut)
async def put_paper_sections(
    paper_id: uuid.UUID,
    body: PaperSectionConfig,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SaveSectionsOut:
    try:
        view, receipt = await save_sections(
            session, user_id=user.id, paper_id=paper_id, proposed=body
        )
    except (ValueError, ValidationError) as error:
        raise InvalidSectionConfigError() from error
    await session.commit()
    return SaveSectionsOut(sections=_out(view), receipt=receipt)


@router.post(
    "/papers/{paper_id}/sections/{section_id}/publish",
    response_model=SectionPublishOut,
    responses={201: {"model": SectionPublishOut}},
)
async def post_section_publish(
    paper_id: uuid.UUID,
    section_id: str,
    request: Request,
    now: NowDep,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    outcome = await publish_section(
        session,
        user_id=user.id,
        paper_id=paper_id,
        section_id=section_id,
        now=now,
        idempotency_key=request.headers.get("Idempotency-Key"),
        plugins_dir=settings.plugins_dir,
    )
    await session.commit()
    body = SectionPublishOut.model_validate(outcome.body).model_dump(mode="json")
    return JSONResponse(
        body, status_code=outcome.status_code, headers={"Cache-Control": "private, no-store"}
    )


@router.post("/papers/{paper_id}/routing/preview", response_model=RoutingPreview)
async def post_routing_preview(
    paper_id: uuid.UUID,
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
            paper_id=paper_id,
            proposed=body.config,
            now=now,
            plugins_dir=settings.plugins_dir,
        )
    except (ValueError, ValidationError) as error:
        raise InvalidSectionConfigError() from error
    return preview
