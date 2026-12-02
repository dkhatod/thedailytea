"""Archive discovery response contracts."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class ArchivePaper(BaseModel):
    id: str
    name: str
    accent: str
    style: Literal["classic"]


class ArchivePapers(BaseModel):
    items: list[ArchivePaper]


class ArchiveEdition(BaseModel):
    id: str
    paper_id: str
    number: int
    composed_at: datetime
    archive_date: date
    item_count: int
    headline: str | None
    source: str | None
    reading_minutes: int | None


class ArchiveEditions(BaseModel):
    items: list[ArchiveEdition]
    next_cursor: str | None
    total: int


class ArchiveMonth(BaseModel):
    month: str
    count: int


class ArchiveMonths(BaseModel):
    total: int
    months: list[ArchiveMonth]
