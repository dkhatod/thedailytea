"""A note on the wire (ADR-0025).

The title is normalised here, not at the database: whitespace collapses to one
line, and a blank title is refused with a 422. A title is how a reader finds the
note again, so "   " is not a name.

`properties` stays a list of typed records owned by the notebook UI. The database
only insists it is an array.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.notes import TITLE_MAX, KeptMark, KeptSource, Note


def _title(value: str) -> str:
    """One non-blank line: whitespace collapses, and "" is refused."""
    text = " ".join(value.split())
    if not text:
        raise ValueError("a note needs a title")
    return text


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=TITLE_MAX)
    body: str = ""
    properties: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def title_present(cls, value: str) -> str:
        return _title(value)


class NotePatch(BaseModel):
    title: str | None = Field(default=None, max_length=TITLE_MAX)
    body: str | None = None
    properties: list[dict[str, Any]] | None = None

    @field_validator("title")
    @classmethod
    def title_present(cls, value: str | None) -> str | None:
        return None if value is None else _title(value)


class NoteOut(BaseModel):
    id: uuid.UUID
    title: str
    body: str
    properties: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_row(cls, row: Note) -> NoteOut:
        return cls(
            id=row.id,
            title=row.title,
            body=row.body,
            properties=row.properties,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )


class NoteList(BaseModel):
    items: list[NoteOut]


class KeptMarkOut(BaseModel):
    """A kept mark, with what the notebook draws it from."""

    highlight_id: uuid.UUID
    item_version_id: uuid.UUID
    block_index: int
    quote: str
    colour: str
    item_title: str | None
    item_url: str | None
    source_name: str | None = None

    @classmethod
    def from_row(cls, row: KeptMark) -> KeptMarkOut:
        return cls(
            highlight_id=row.highlight_id,
            item_version_id=row.item_version_id,
            block_index=row.block_index,
            quote=row.quote,
            colour=row.colour,
            item_title=row.item_title,
            item_url=row.item_url,
            source_name=row.source_name,
        )


class KeptSourceOut(BaseModel):
    """A kept article, enough to name it and open it."""

    item_id: uuid.UUID
    item_title: str | None
    item_url: str | None

    @classmethod
    def from_row(cls, row: KeptSource) -> KeptSourceOut:
        return cls(item_id=row.item_id, item_title=row.item_title, item_url=row.item_url)


class KeptOut(BaseModel):
    """What one note keeps, in the order the reader kept it.

    Joined content, not ids: the notebook draws the quote and the article title, so
    the alternative is a second round trip per kept row. Ids stay in the payload
    because releasing a keep names the row.
    """

    marks: list[KeptMarkOut]
    sources: list[KeptSourceOut]
    #: Highlights the reader set aside for this note. Ids only: the notebook
    #: already holds the mark, so a second copy of its quote would be dead weight.
    aside: list[uuid.UUID]
