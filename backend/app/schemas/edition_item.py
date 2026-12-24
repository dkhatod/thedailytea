"""One edition item row as the reader receives it."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class EditionItemEntry(BaseModel):
    section_key: str
    position: int
    item_id: str | None = None
    item_version_id: str | None = None
    type: str | None = None
    title: str | None = None
    url: str | None = None
    open_at: Literal["reader", "source"] = "reader"
    published_at: datetime | None = None
    source: str | None = None
    source_id: str | None = None
    summary: str | None = None
    body: list[dict[str, object]] | None = None
    author: str | None = None
    image: dict[str, object] | None = None
    reasons: list[dict[str, object]]
