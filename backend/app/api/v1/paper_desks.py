"""A paper's section choices (ADR-0138).

- `GET /v1/profiles/{id}/desks` — every style section with the reader's choice, or the style's
  own defaults when they have made none.
- `PUT /v1/profiles/{id}/desks` — replace the choices. A section the body omits returns to the
  style's default. An unknown section or room is a 422 that names the fix.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, require_same_origin
from app.core.auth.service import AuthenticatedUser
from app.curated.contracts.style import Style
from app.curated.styles import load_style
from app.services.desk_contributors import latest_contributors
from app.services.paper_desks import ROOMS, DeskChoice, followed_style, get_choices, set_choices
from app.services.paper_errors import InvalidDeskChoiceError
from app.services.papers import get_paper

router = APIRouter(prefix="/v1", tags=["papers"], dependencies=[Depends(require_same_origin)])


class DeskChoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    desk_id: str = Field(min_length=1, max_length=64)
    room: str = "usual"
    hidden: bool = False
    position: int | None = Field(default=None, ge=0, le=999)


class DesksIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    desks: list[DeskChoiceIn] = Field(max_length=64)


class DeskOut(BaseModel):
    desk_id: str
    name: str
    room: str
    hidden: bool
    position: int | None
    #: The section this one sits under (a topic under News), from the style's `parent`.
    parent: str | None
    #: What the style does with no choice: an opt-in desk starts hidden.
    default_hidden: bool
    stated: bool
    recent_sources: list[str] = Field(default_factory=list)


class DesksOut(BaseModel):
    rooms: list[str]
    desks: list[DeskOut]


def _out(choices: list[DeskChoice], style: Style | None = None) -> DesksOut:
    style = style or load_style("magazine")
    said = {choice.desk_id: choice for choice in choices}
    rows = []
    for row in sorted(style.desks, key=lambda one: (one.position, one.id)):
        choice = said.get(row.id)
        rows.append(
            DeskOut(
                desk_id=row.id,
                name=row.name,
                room=choice.room if choice else "usual",
                hidden=choice.hidden if choice else (row.hidden and not row.fallback),
                position=choice.position if choice else None,
                parent=row.parent,
                default_hidden=row.hidden and not row.fallback,
                stated=choice is not None,
            )
        )
    return DesksOut(rooms=list(ROOMS), desks=rows)


@router.get("/profiles/{profile_id}/desks", response_model=DesksOut)
async def get_paper_desks(
    profile_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> DesksOut:
    await get_paper(session, user_id=user.id, profile_id=profile_id)
    style = await followed_style(session, user_id=user.id, profile_id=profile_id)
    out = _out(await get_choices(session, user_id=user.id, profile_id=profile_id), style)
    recent = await latest_contributors(session, user_id=user.id, profile_id=profile_id)
    for row in out.desks:
        row.recent_sources = recent.get(row.desk_id, [])
    return out


@router.put("/profiles/{profile_id}/desks", response_model=DesksOut)
async def put_paper_desks(
    profile_id: uuid.UUID,
    body: DesksIn,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> DesksOut:
    await get_paper(session, user_id=user.id, profile_id=profile_id)
    try:
        kept = await set_choices(
            session,
            user_id=user.id,
            profile_id=profile_id,
            choices=[DeskChoice(**one.model_dump()) for one in body.desks],
            style=await followed_style(session, user_id=user.id, profile_id=profile_id),
        )
    except ValueError as error:
        raise InvalidDeskChoiceError() from error
    await session.commit()
    return _out(kept, await followed_style(session, user_id=user.id, profile_id=profile_id))
