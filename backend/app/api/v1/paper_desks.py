"""A paper's section choices (ADR-0138).

- `GET /v1/papers/{id}/desks` — every style section with the reader's choice, or the style's
  own defaults when they have made none.
- `PUT /v1/papers/{id}/desks` — replace the choices. A section the body omits returns to the
  style's default. An unknown section or room is a 422 that names the fix.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.api.v1.paper_desks_shapes import DesksIn, DesksOut, desks_out
from app.core.auth.service import AuthenticatedUser
from app.services.desk_contributors import latest_contributors
from app.services.paper_desks import DeskChoice, followed_style, get_choices, set_choices
from app.services.paper_errors import InvalidDeskChoiceError
from app.services.papers import get_paper

router = APIRouter(prefix="/v1", tags=["papers"], dependencies=[Depends(require_same_origin)])


@router.get("/papers/{paper_id}/desks", response_model=DesksOut)
async def get_paper_desks(
    paper_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> DesksOut:
    await get_paper(session, user_id=user.id, profile_id=paper_id)
    style = await followed_style(session, user_id=user.id, profile_id=paper_id)
    out = desks_out(await get_choices(session, user_id=user.id, profile_id=paper_id), style)
    recent = await latest_contributors(session, user_id=user.id, profile_id=paper_id)
    for row in out.desks:
        row.recent_sources = recent.get(row.desk_id, [])
    return out


@router.put("/papers/{paper_id}/desks", response_model=DesksOut)
async def put_paper_desks(
    paper_id: uuid.UUID,
    body: DesksIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> DesksOut:
    await get_paper(session, user_id=user.id, profile_id=paper_id)
    try:
        kept = await set_choices(
            session,
            user_id=user.id,
            profile_id=paper_id,
            choices=[DeskChoice(**one.model_dump()) for one in body.desks],
            style=await followed_style(session, user_id=user.id, profile_id=paper_id),
        )
    except ValueError as error:
        raise InvalidDeskChoiceError() from error
    await session.commit()
    return desks_out(kept, await followed_style(session, user_id=user.id, profile_id=paper_id))
