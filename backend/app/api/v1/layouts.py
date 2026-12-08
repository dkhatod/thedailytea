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

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.core.papers import LAYOUT_PRESETS
from app.schemas.layouts import LayoutIn, LayoutOut
from app.services.layout_resolved import resolved_presets
from app.services.layout_store import get_layout, set_layout

router = APIRouter(prefix="/v1", tags=["papers"], dependencies=[Depends(require_same_origin)])

# Every response here answers with the keys it was given: `exclude_unset` keeps a
# section that declares no `blocks` from gaining `"blocks": null`, which the next
# save would then store. The model is the shape; this is how it travels.


@router.get(
    "/profiles/{profile_id}/layout",
    response_model=LayoutOut,
    response_model_exclude_unset=True,
)
async def get_paper_layout(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> LayoutOut:
    return LayoutOut(
        layout=await get_layout(session, user_id=user.id, profile_id=profile_id),
        presets=resolved_presets(LAYOUT_PRESETS),
    )


@router.put(
    "/profiles/{profile_id}/layout",
    response_model=LayoutOut,
    response_model_exclude_unset=True,
)
async def put_paper_layout(
    profile_id: uuid.UUID,
    body: LayoutIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> LayoutOut:
    layout = await set_layout(session, user_id=user.id, profile_id=profile_id, layout=body.layout)
    # Construction is the validation (Q74): a projection this contract cannot
    # state fails here, before the commit, and the session rolls back. The other
    # order tells the editor the save failed while the save is real.
    written = LayoutOut(layout=layout, presets=resolved_presets(LAYOUT_PRESETS))
    await session.commit()
    return written
