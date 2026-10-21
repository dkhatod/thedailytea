"""Source and paper routes for the Substack story (docs/auth-and-api.md §4).

- `POST /v1/sources/substack` — follow a Substack in a paper.
- `PATCH /v1/sources/{id}/extraction` — edit an RSS source's extraction
  settings, any time after it's added (docs/adr/0013).
- `GET /v1/profiles/default` — STAND-IN for onboarding: the user's paper,
  created on first call.
- `GET /v1/profiles/{id}/sources` — the paper's sources with fetch health.

Edition and job routes belong to TASK-DK0003.
"""

from __future__ import annotations

import datetime as dt
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.services.papers import get_or_create_default, list_paper_sources
from app.services.sources import add_substack, extraction_fields, update_source_extraction

router = APIRouter(prefix="/v1", tags=["sources"], dependencies=[Depends(require_same_origin)])


class PaperOut(BaseModel):
    id: uuid.UUID
    name: str


class SourceOut(BaseModel):
    id: uuid.UUID
    alias: str
    name: str
    plugin_id: str
    feed_url: str | None
    # unknown | ok | degraded | failed (docs/plugins.md §6)
    health: str
    last_run_status: str | None
    last_run_error: str | None
    last_run_at: dt.datetime | None
    # Extraction settings (docs/adr/0013). Always present, defaulted to
    # today's behavior for a source with no explicit config keys.
    full_text: bool
    include_images: bool


class AddSubstackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handle_or_url: str = Field(min_length=1, max_length=512)
    # Omitted: the user's default paper (created if they have none).
    profile_id: uuid.UUID | None = None


class AddSubstackResponse(BaseModel):
    source_id: uuid.UUID
    profile_id: uuid.UUID
    alias: str
    name: str
    feed_url: str
    # False when the user already followed this publication (it is reused).
    created: bool


class UpdateExtractionRequest(BaseModel):
    """Both fields optional: a partial update leaves the other setting as-is."""

    model_config = ConfigDict(extra="forbid")

    full_text: bool | None = None
    include_images: bool | None = None


class SourceExtractionOut(BaseModel):
    id: uuid.UUID
    full_text: bool
    include_images: bool


@router.post("/sources/substack", status_code=201, response_model=AddSubstackResponse)
async def post_substack(
    body: AddSubstackRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AddSubstackResponse:
    result = await add_substack(
        session, user_id=user.id, handle_or_url=body.handle_or_url, profile_id=body.profile_id
    )
    await session.commit()
    return AddSubstackResponse(
        source_id=result.source_id,
        profile_id=result.profile_id,
        alias=result.alias,
        name=result.name,
        feed_url=result.feed_url,
        created=result.created,
    )


@router.get("/profiles/default", response_model=PaperOut)
async def get_default_paper(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> PaperOut:
    profile = await get_or_create_default(session, user_id=user.id)
    await session.commit()
    return PaperOut(id=profile.id, name=profile.name)


@router.get("/profiles/{profile_id}/sources", response_model=list[SourceOut])
async def get_paper_sources(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[SourceOut]:
    linked = await list_paper_sources(session, user_id=user.id, profile_id=profile_id)
    out = []
    for ls in linked:
        full_text, include_images = extraction_fields(ls.source)
        out.append(
            SourceOut(
                id=ls.source.id,
                alias=ls.alias,
                name=ls.source.name,
                plugin_id=ls.source.plugin_id,
                feed_url=url if isinstance(url := ls.source.config.get("url"), str) else None,
                health=ls.source.health,
                last_run_status=ls.last_run_status,
                last_run_error=ls.last_run_error,
                last_run_at=ls.last_run_at,
                full_text=full_text,
                include_images=include_images,
            )
        )
    return out


@router.patch("/sources/{source_id}/extraction", response_model=SourceExtractionOut)
async def patch_source_extraction(
    source_id: uuid.UUID,
    body: UpdateExtractionRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> SourceExtractionOut:
    source = await update_source_extraction(
        session,
        user_id=user.id,
        source_id=source_id,
        full_text=body.full_text,
        include_images=body.include_images,
    )
    await session.commit()
    full_text, include_images = extraction_fields(source)
    return SourceExtractionOut(id=source.id, full_text=full_text, include_images=include_images)
