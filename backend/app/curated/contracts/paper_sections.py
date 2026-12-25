"""Paper sections and material routing: the reader's sections, routes and forecast.

One model for the paper's section configuration and its deterministic routing. A paper
section is a projection of the shared section request (SectionInput): its id, name, intent,
mode and constraints are the engine's own fields. A paper-owned section and a style desk
shaped by the reader share this record; a subsection is a section whose parent is top-level.
Routing combines material capabilities, section eligibility, source Home/Also/Never routes,
section priority/caps and recency, and emits structured {kind, code, params} reasons.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import Field, model_validator

from .common import CODE, CuratedModel, Reason
from .procedural_section import (
    MaterialKind,
    SectionConstraints,
    SectionGraph,
    SectionInput,
    SectionIntent,
    SectionMode,
    SectionOffer,
)

Room = Literal["less", "usual", "more"]
RouteRelation = Literal["home", "also", "never"]
ROOMS: tuple[str, ...] = ("less", "usual", "more")
RELATIONS: tuple[str, ...] = ("home", "also", "never")
_SECTION_ID = r"^[a-z][a-z0-9_-]{0,47}$"
_SOURCE_KEY = r"^[a-z0-9][a-z0-9-]{0,31}$"


class PaperSectionSpec(CuratedModel):
    """One paper section: its identity, place, intent and accepted material constraints."""

    id: str = Field(min_length=1, max_length=48, pattern=_SECTION_ID)
    name: str = Field(min_length=1, max_length=80)
    parent: str | None = Field(default=None, max_length=48, pattern=_SECTION_ID)
    position: int = Field(default=0, ge=0, le=999)
    hidden: bool = False
    room: Room = "usual"
    intent: SectionIntent = Field(default_factory=SectionIntent)
    mode: SectionMode = "derived"
    constraints: SectionConstraints = Field(default_factory=SectionConstraints)
    priority: int = Field(default=0, ge=0, le=99)
    cap: int | None = Field(default=None, ge=1, le=99)
    fallback: bool = False

    def to_section_input(
        self, offers: Sequence[SectionOffer], *, graph: SectionGraph | None = None
    ) -> SectionInput | None:
        """The shared section request for these offers, or None when the section has none."""
        if not offers:
            return None
        return SectionInput(
            id=self.id,
            name=self.name,
            intent=self.intent,
            mode=self.mode,
            constraints=self.constraints,
            graph=graph,
            sources=tuple(offers),
        )


class SourceRoute(CuratedModel):
    """One source's relation to one section: its Home, an Also, or a Never."""

    source: str = Field(min_length=1, max_length=32, pattern=_SOURCE_KEY)
    section: str = Field(min_length=1, max_length=48, pattern=_SECTION_ID)
    relation: RouteRelation


class PaperSectionConfig(CuratedModel):
    """The paper's whole section configuration: sections, one-level subsections, routes, graph."""

    sections: tuple[PaperSectionSpec, ...] = ()
    routes: tuple[SourceRoute, ...] = ()
    graph: SectionGraph = Field(default_factory=SectionGraph)

    @model_validator(mode="after")
    def _sections_form_one_level_tree(self) -> PaperSectionConfig:
        by_id: dict[str, PaperSectionSpec] = {}
        for section in self.sections:
            if section.id in by_id:
                raise ValueError(
                    f"section {section.id!r} is named twice; Fix: give each section one id"
                )
            by_id[section.id] = section
        for section in self.sections:
            if section.parent is None:
                continue
            if section.parent == section.id:
                raise ValueError(
                    f"section {section.id!r} is its own parent; Fix: name another parent"
                )
            parent = by_id.get(section.parent)
            if parent is None:
                raise ValueError(
                    f"section {section.id!r} names unknown parent {section.parent!r}; "
                    "Fix: name a top-level section or leave parent empty"
                )
            if parent.parent is not None:
                raise ValueError(
                    f"section {section.id!r} nests under subsection {parent.id!r}; "
                    "Fix: subsections sit one level under a top-level section"
                )
        positions: dict[tuple[str | None, int], str] = {}
        for section in self.sections:
            key = (section.parent, section.position)
            if key in positions:
                raise ValueError(
                    f"sections {positions[key]!r} and {section.id!r} share position"
                    f" {section.position}; Fix: give siblings distinct positions"
                )
            positions[key] = section.id
        fallbacks = [section.id for section in self.sections if section.fallback]
        if len(fallbacks) > 1:
            raise ValueError(
                f"more than one fallback section ({', '.join(fallbacks)}); "
                "Fix: mark at most one section as fallback"
            )
        for section in self.sections:
            if section.fallback and section.hidden:
                raise ValueError(
                    f"fallback section {section.id!r} is hidden; Fix: the fallback cannot be hidden"
                )
            if section.fallback and section.parent is not None:
                raise ValueError(
                    f"subsection {section.id!r} is the fallback; Fix: keep fallback top-level"
                )
        self._routes_are_coherent(by_id)
        return self

    def _routes_are_coherent(self, by_id: dict[str, PaperSectionSpec]) -> None:
        seen: set[tuple[str, str]] = set()
        homes: dict[str, str] = {}
        also_or_never: set[tuple[str, str]] = set()
        for route in self.routes:
            if route.section not in by_id:
                raise ValueError(
                    f"route names unknown section {route.section!r}; "
                    "Fix: name a section in this paper"
                )
            pair = (route.source, route.section)
            if pair in seen:
                raise ValueError(
                    f"source {route.source!r} is both home and also/never in {route.section!r}; "
                    "Fix: a home needs no also or never in its own section"
                )
            seen.add(pair)
            if route.relation == "home":
                if route.source in homes:
                    raise ValueError(
                        f"source {route.source!r} names two homes; Fix: one home per source"
                    )
                homes[route.source] = route.section
            else:
                also_or_never.add(pair)
        for source, home in homes.items():
            if (source, home) in also_or_never:
                raise ValueError(
                    f"source {source!r} is both home and also/never in {home!r}; "
                    "Fix: a home needs no also or never in its own section"
                )


class Placement(CuratedModel):
    """One material's placement in the forecast, with the ladder of reasons that chose it."""

    offer: str
    item_id: str | None = None
    source: str
    title: str | None = None
    kind: MaterialKind
    capabilities: tuple[str, ...]
    published_at: str | None = None
    section: str | None = None
    position: int | None = None
    reasons: tuple[Reason, ...] = ()


class SectionForecast(CuratedModel):
    """One section's ordered material and the section-level reasons of the forecast."""

    section: str
    name: str
    parent: str | None = None
    position: int = 0
    hidden: bool = False
    cap: int | None = None
    items: tuple[Placement, ...] = ()
    reasons: tuple[Reason, ...] = ()


class RoutingForecast(CuratedModel):
    """Every section's material in reading order, and the materials that found no section."""

    sections: tuple[SectionForecast, ...] = ()
    unfiled: tuple[Placement, ...] = ()
    reasons: tuple[Reason, ...] = ()


ChangeCode = Literal[
    "section_created",
    "section_updated",
    "section_deleted",
    "route_added",
    "route_removed",
    "graph_updated",
]


class ReceiptChange(CuratedModel):
    """One difference between the saved configuration and the proposed one."""

    code: ChangeCode
    section: str | None = None
    source: str | None = None
    relation: RouteRelation | None = None


class UnfiledSource(CuratedModel):
    """One source moved to Unfiled because its home section was deleted or hidden."""

    source: str
    from_section: str | None = None
    code: str = Field(min_length=1, pattern=CODE)


class RoutingReceipt(CuratedModel):
    """What a save or preview changed, and what it moved to Unfiled without deleting anything."""

    changes: tuple[ReceiptChange, ...] = ()
    dropped_routes: tuple[SourceRoute, ...] = ()
    unfiled_sources: tuple[UnfiledSource, ...] = ()
    unfiled: tuple[Placement, ...] = ()


class RoutingPreview(CuratedModel):
    """A dry-run of a proposed configuration against the paper's current material."""

    forecast: RoutingForecast
    receipt: RoutingReceipt


__all__ = [
    "RELATIONS",
    "ROOMS",
    "ChangeCode",
    "PaperSectionConfig",
    "PaperSectionSpec",
    "Placement",
    "ReceiptChange",
    "Room",
    "RouteRelation",
    "RoutingForecast",
    "RoutingPreview",
    "RoutingReceipt",
    "SectionForecast",
    "SourceRoute",
    "UnfiledSource",
]
