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

from app.core.notes import TITLE_MAX, Note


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


class KeptOut(BaseModel):
    """What one note keeps: mark ids and article ids, in the order kept.

    Ids only. Rendering a kept mark needs its quote, and rendering a kept article
    needs its title; both belong to the endpoint that draws them, so the notebook
    does not carry a second copy that can drift.
    """

    marks: list[uuid.UUID]
    sources: list[uuid.UUID]
