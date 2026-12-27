"""Shared result records for the procedural section path."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import PagePlan, Primitive
from app.curated.contracts.procedural_section import SectionObligation, SectionOffer

from .section_text import Box


@dataclass(frozen=True)
class BuiltBlock:
    source_id: str
    kind: str
    primitives: list[Primitive]
    boxes: dict[str, Box]
    height: int
    used_paragraphs: int = 0
    total_paragraphs: int = 0
    words_kept: int = 0
    words_total: int = 0
    reasons: tuple[Reason, ...] = ()


@dataclass(frozen=True)
class Resolution:
    status: str
    reasons: tuple[Reason, ...]
    ordered: tuple[SectionOffer, ...] = ()
    featured: SectionOffer | None = None
    hero: SectionOffer | None = None
    palette_source: SectionOffer | None = None
    palette_rule: str | None = None
    optional: tuple[str, ...] = ()
    excluded: tuple[str, ...] = ()
    obligations: tuple[SectionObligation, ...] = ()
    forms: dict[str, str] = field(default_factory=dict)
    capabilities: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SectionResult:
    frame_id: str
    form: str | None
    plan: PagePlan | None
    reasons: tuple[Reason, ...]
    refused: bool = False
    used_paragraphs: int = 0
    total_paragraphs: int = 0
    dropped: tuple[str, ...] = ()
    runs: dict[str, object] = field(default_factory=dict)
