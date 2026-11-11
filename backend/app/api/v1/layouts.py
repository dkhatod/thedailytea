"""Paper layout routes (ADR-0038; TASK-DK0098).

- `GET /v1/profiles/{id}/layout` — the stored layout, as authored.
- `PUT /v1/profiles/{id}/layout` — replace it. The body is validated by
  `services.layouts.validate_layout`; a bad layout returns every fault as
  `{field, code}`.

The layout is user-owned JSON, so it travels whole. A change applies to the
next edition: a printed edition keeps the placements it was composed with.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.core.papers import LAYOUT_PRESETS
from app.services.layout_resolved import resolved_presets
from app.services.layouts import get_layout, set_layout

router = APIRouter(prefix="/v1", tags=["papers"], dependencies=[Depends(require_same_origin)])


class LayoutIn(BaseModel):
    """The wrapper exists so an unknown top-level key is refused before the
    validator runs, and so the free-form part is contained."""

    model_config = ConfigDict(extra="forbid")

    layout: dict[str, Any]


class LayoutOut(BaseModel):
    layout: dict[str, Any]
    # The named presets, so the editor can add a section from one and "Reset"
    # without hardcoding a shape the backend owns (design §9: add from a preset).
    presets: dict[str, dict[str, Any]]


@router.get("/profiles/{profile_id}/layout", response_model=LayoutOut)
async def get_paper_layout(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> LayoutOut:
    return LayoutOut(
        layout=await get_layout(session, user_id=user.id, profile_id=profile_id),
        presets=resolved_presets(LAYOUT_PRESETS),
    )


@router.put("/profiles/{profile_id}/layout", response_model=LayoutOut)
async def put_paper_layout(
    profile_id: uuid.UUID,
    body: LayoutIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> LayoutOut:
    layout = await set_layout(session, user_id=user.id, profile_id=profile_id, layout=body.layout)
    await session.commit()
    return LayoutOut(layout=layout, presets=resolved_presets(LAYOUT_PRESETS))
