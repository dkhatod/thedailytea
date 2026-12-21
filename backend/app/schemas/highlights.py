"""Marks in the margin on the wire (ADR-0014).

The range is validated here as well as in the database: an empty or inverted
range would draw nothing, and a colour outside the set has no stylesheet, so both
are refused at the edge with a 422 rather than stored and discovered later. A
comment is a mark that carries words, so a blank or whitespace-only `note` is
refused too: silence is a bare highlight, and the reader says so with None.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.highlights import Highlight

Colour = Literal["amber", "sky", "rose", "sage"]


def _comment(value: str | None) -> str | None:
    """A comment is words or it is nothing; there is no empty comment."""
    if value is None:
        return None
    text = value.strip()
    if not text:
        raise ValueError("a comment cannot be empty")
    return text


class HighlightCreate(BaseModel):
    item_version_id: uuid.UUID
    block_index: int = Field(ge=0)
    start_offset: int = Field(ge=0)
    end_offset: int
    quote: str = Field(min_length=1, max_length=4000)
    colour: Colour = "amber"
    note: str | None = Field(default=None, max_length=4000)
    # The edition this mark was made in, when the reader is reading one.
    # Verified against actual inclusion at capture; absent stays honestly
    # unattributed rather than guessed later (slice E2).
    edition_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def range_must_be_ordered(self) -> HighlightCreate:
        if self.end_offset <= self.start_offset:
            raise ValueError("end_offset must be greater than start_offset")
        return self

    @field_validator("note")
    @classmethod
    def note_cannot_be_blank(cls, value: str | None) -> str | None:
        return _comment(value)


class HighlightPatch(BaseModel):
    colour: Colour | None = None
    note: str | None = Field(default=None, max_length=4000)

    @field_validator("note")
    @classmethod
    def note_cannot_be_blank(cls, value: str | None) -> str | None:
        return _comment(value)


class HighlightOut(BaseModel):
    id: uuid.UUID
    item_version_id: uuid.UUID
    block_index: int
    start_offset: int
    end_offset: int
    quote: str
    colour: str
    note: str | None
    created_at: datetime

    @classmethod
    def from_row(cls, row: Highlight) -> HighlightOut:
        return cls(
            id=row.id,
            item_version_id=row.item_version_id,
            block_index=row.block_index,
            start_offset=row.start_offset,
            end_offset=row.end_offset,
            quote=row.quote,
            colour=row.colour,
            note=row.note,
            created_at=row.created_at,
        )


class HighlightList(BaseModel):
    items: list[HighlightOut]
