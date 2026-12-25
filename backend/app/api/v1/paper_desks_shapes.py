"""Wire shapes for a paper's section choices."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.curated.contracts.style import Style
from app.curated.styles import load_style
from app.services.paper_desks import ROOMS, DeskChoice
from app.services.paper_reader_desks import READER_DESK_ID


class DeskChoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    desk_id: str = Field(min_length=1, max_length=64)
    room: str = "usual"
    hidden: bool = False
    position: int | None = Field(default=None, ge=0, le=999)
    name: str | None = Field(default=None, max_length=64)
    parent_desk_id: str | None = Field(default=None, max_length=64)
    cloth: str | None = Field(default=None, max_length=32)


class DesksIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    desks: list[DeskChoiceIn] = Field(max_length=64)


class DeskOut(BaseModel):
    desk_id: str
    name: str
    room: str
    hidden: bool
    position: int | None
    parent: str | None
    default_hidden: bool
    stated: bool
    recent_sources: list[str] = Field(default_factory=list)
    cloth: str | None = None


class DesksOut(BaseModel):
    rooms: list[str]
    desks: list[DeskOut]


def desks_out(choices: list[DeskChoice], style: Style | None = None) -> DesksOut:
    style = style or load_style("magazine")
    said = {choice.desk_id: choice for choice in choices}
    style_ids = {row.id for row in style.desks}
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
                cloth=choice.cloth if choice else None,
            )
        )
    readers = [
        choice
        for choice in choices
        if choice.desk_id not in style_ids and READER_DESK_ID.fullmatch(choice.desk_id)
    ]
    for choice in sorted(
        readers, key=lambda one: (one.position is None, one.position or 0, one.desk_id)
    ):
        rows.append(
            DeskOut(
                desk_id=choice.desk_id,
                name=choice.name or choice.desk_id,
                room=choice.room,
                hidden=choice.hidden,
                position=choice.position,
                parent=choice.parent_desk_id,
                default_hidden=False,
                stated=True,
                cloth=choice.cloth,
            )
        )
    return DesksOut(rooms=list(ROOMS), desks=rows)
