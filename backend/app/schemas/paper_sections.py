"""API wire shapes for paper sections, source routes and routing preview.

They add only presentation fields (`origin`, `source_id`, `rooms`) to the contracts in
`app.curated.contracts.paper_sections`; the contracts stay the one owner of the data.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.curated.contracts.paper_sections import (
    PaperSectionConfig,
    RoutingReceipt,
    SourceRoute,
)
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionGraph,
    SectionIntent,
    SectionMode,
)


class SectionOut(BaseModel):
    id: str
    name: str
    parent: str | None
    position: int
    hidden: bool
    room: str
    origin: Literal["style", "custom"]
    intent: SectionIntent
    mode: SectionMode
    constraints: SectionConstraints
    priority: int
    cap: int | None
    fallback: bool


class RouteOut(BaseModel):
    source: str
    source_id: uuid.UUID | None = None
    section: str
    relation: str


class SectionsOut(BaseModel):
    rooms: list[str]
    sections: list[SectionOut]
    routes: list[RouteOut]
    graph: SectionGraph


class SaveSectionsOut(BaseModel):
    sections: SectionsOut
    receipt: RoutingReceipt


class SectionPublishOut(BaseModel):
    edition_id: str
    paper_id: str
    section_id: str
    number: int
    local_date: date
    composed_at: datetime
    trigger: str


class RoutingPreviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: PaperSectionConfig | None = None


__all__ = [
    "RouteOut",
    "RoutingPreviewIn",
    "SaveSectionsOut",
    "SectionOut",
    "SectionPublishOut",
    "SectionsOut",
    "SourceRoute",
]
