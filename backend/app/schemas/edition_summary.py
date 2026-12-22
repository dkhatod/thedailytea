"""Edition list/lookup summary shape and its one row mapper."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import Any, cast

from pydantic import BaseModel
from sqlalchemy.engine import RowMapping


class EditionSummary(BaseModel):
    id: str
    number: int
    local_date: date
    composed_at: datetime
    status: str
    item_count: int
    cut_window_count: int
    cut_seen_count: int
    cut_count: int

    @classmethod
    def from_row(cls, row: Mapping[str, Any] | RowMapping) -> EditionSummary:
        return cls(
            id=str(row["id"]),
            number=int(row["number"]),
            local_date=cast("date", row["local_date"]),
            composed_at=cast("datetime", row["composed_at"]),
            status=str(row["status"]),
            item_count=int(row["item_count"]),
            cut_window_count=int(row["cut_window_count"]),
            cut_seen_count=int(row["cut_seen_count"]),
            cut_count=int(row["cut_count"]),
        )


class EditionListResponse(BaseModel):
    items: list[EditionSummary]
    next_cursor: str | None = None
