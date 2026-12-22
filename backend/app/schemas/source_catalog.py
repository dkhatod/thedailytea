"""Wire shapes for the metadata-only source catalog."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field


class SourceCatalogItem(BaseModel):
    id: str
    name: str
    description: str
    topic: str | None
    url: str
    plugin_id: str
    type_label: str
    added_to_paper: bool
    source_id: uuid.UUID | None


class SourceCatalogOut(BaseModel):
    items: list[SourceCatalogItem]


class SuggestionAddRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: uuid.UUID | None = None
    verify: bool = True
    tags: list[str] | None = Field(default=None, max_length=12)
