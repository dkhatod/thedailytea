"""Wire shapes for account-scoped stored-reading search."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ItemSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(default="", max_length=200)
    limit: int = Field(default=20, ge=1, le=50)
    cursor: str | None = Field(default=None, max_length=2048)
    # ADR-0035: default to what the system has printed for this account
    # (`profile_item_seen`). `False` searches ADR-0028's whole stored pool.
    seen_only: bool = True

    @field_validator("query")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized.split()) > 12:
            raise ValueError("too many search terms")
        # A NUL survives the squeeze and Postgres text parameters cannot
        # carry one (the search would answer 500); no stored text can
        # contain it either, so refusing it loses no match.
        if "\x00" in normalized:
            raise ValueError("query cannot contain a NUL byte")
        return normalized


class ItemSearchResult(BaseModel):
    item_id: uuid.UUID
    item_version_id: uuid.UUID
    source_id: uuid.UUID
    source_name: str
    type: str
    title: str | None
    url: str | None
    published_at: datetime | None
    fetched_at: datetime


class ItemSearchResponse(BaseModel):
    items: list[ItemSearchResult]
    next_cursor: str | None
