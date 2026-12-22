"""Paper wire shapes: the paper plus its authoritative calendar observation."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class PaperOut(BaseModel):
    id: uuid.UUID
    name: str
    # why: paper schedule snapshot; null when a stored zone is unreadable · docs/data-model.md
    timezone: str | None
    # why: captured server observation instant for this response · docs/data-model.md
    as_of: datetime
    # why: paper-local calendar date at as_of; null when unreadable · docs/data-model.md
    today: date | None


class PaperCreate(BaseModel):
    """Create a paper: a name.

    Its schedule starts from the reader's default cadence (changeable
    afterwards in Paper Settings); the curated engine composes every paper."""

    name: str = Field(min_length=1, max_length=80)

    @field_validator("name", mode="after")
    @classmethod
    def name_cannot_be_blank(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("a paper needs a name")
        return clean
