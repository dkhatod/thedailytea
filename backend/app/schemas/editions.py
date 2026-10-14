"""Response models for the edition routes (app/api/v1/editions.py).

Data shapes only — no routing, no errors, no I/O. Importable by tests,
workers and future route modules without pulling in the router.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class JobStatusResponse(BaseModel):
    status: str
    error: str | None = None


class EditionSummary(BaseModel):
    id: str
    number: int
    composed_at: datetime
    status: str
    item_count: int
    cut_window_count: int
    cut_seen_count: int
    cut_count: int


class EditionListResponse(BaseModel):
    items: list[EditionSummary]
    next_cursor: str | None = None


class EditionItemEntry(BaseModel):
    section_key: str
    position: int
    type: str | None = None
    title: str | None = None
    url: str | None = None
    published_at: datetime | None = None
    source: str | None = None
    summary: str | None = None
    body: list[dict[str, object]] | None = None
    author: str | None = None
    image: dict[str, object] | None = None
    reasons: list[dict[str, object]]


class EditionDetailResponse(BaseModel):
    id: str
    profile_id: str
    number: int
    composed_at: datetime
    status: str
    frozen_layout: dict[str, object]
    frozen_sources: dict[str, object]
    cut_window_count: int
    cut_seen_count: int
    items: list[EditionItemEntry]


class EditionCutEntry(BaseModel):
    section_key: str
    item_version_id: str | None = None
    source_id: str | None = None
    title: str | None = None
    url: str | None = None
    reasons: list[dict[str, object]]


class EditionCutsResponse(BaseModel):
    items: list[EditionCutEntry]
