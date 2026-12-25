"""Typed contract for one procedural section: offers, request, forms and obligations.

A section is composed through the composition pack front door: the pack ships a
`section.json` row (this contract), style rows it adds, and a preview fixture
(`SectionPreview`) naming offers and the section request. The composer resolves the
request into source-kind-pure blocks, measures them in the existing style's frames,
and emits a standard `PagePlan`. No second engine, parser or template runtime.
"""

from __future__ import annotations

from typing import Any, Literal, cast, get_args

from pydantic import Field, model_validator

from .blocks import Picture
from .common import SCHEMA_VERSION, CuratedModel, Reason

SECTION_FILE = "section.json"

SectionKind = Literal["release", "article", "image", "events"]
SectionMode = Literal["derived", "arranged"]
FormName = Literal["plate_hero", "band_hero", "essay_lead"]
ObligationCode = Literal["atomic", "before", "together", "subordinate", "protected"]


KINDS = {
    "section": "editor",
    "constraint": "editor",
    "source": "facts",
    "palette": "art",
    "rendition": "material",
    "clip": "layout",
}


def reason(family: str, event: str, /, **params: str | int | float | bool) -> Reason:
    """One structured reason from scalar params, never prose."""
    return Reason(kind=cast(Any, KINDS.get(family, family)), code=event, params=params)


class SectionEvent(CuratedModel):
    """One stated event start: exact aware ISO instant, id and label."""

    id: str = ""
    label: str = ""
    at: str = ""


class SectionFacts(CuratedModel):
    """The typed material an offer states; a missing required fact excludes the source."""

    title: str | None = None
    artist: str | None = None
    date: str | None = None
    label: str | None = None
    deck: str | None = None
    byline: str | None = None
    reading_minutes: int | None = Field(default=None, ge=1)
    body: tuple[str, ...] = ()
    tracks: tuple[str, ...] = ()
    tracklist_complete: bool = False
    credits: tuple[str, ...] = ()
    caption: str | None = None
    credit: str | None = None
    alt: str | None = None
    zone: str | None = None
    events: tuple[SectionEvent, ...] = ()


class SectionOffer(CuratedModel):
    """One source the paper may place in the section, with its offered picture and credit."""

    id: str = Field(min_length=1, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    kind: SectionKind
    priority: int = 99
    capabilities: tuple[str, ...] = ()
    facts: SectionFacts
    picture: Picture | None = None
    credit: str | None = None


class SectionIntent(CuratedModel):
    """What the editor asks the section to do; data names the form preference it selects."""

    emphasis: str = Field(default="image_first", pattern=r"^[a-z][a-z0-9_]*$")


class SectionObligation(CuratedModel):
    """One hard relationship the emitted primitives must hold.

    `a` and `b` name a source id or a `kind:part` reference (for example
    `release:tracklist`), resolved against every source of that kind.
    """

    code: ObligationCode
    a: str = ""
    b: str = ""
    min_gap_px: int = Field(default=0, ge=0)
    max_gap_px: int | None = Field(default=None, ge=0)


class SectionRequirement(CuratedModel):
    """One explicit constraint the resolution must satisfy or refuse."""

    code: str = Field(min_length=1)
    source: str | None = None


class SectionConstraints(CuratedModel):
    """The editorial request: eligibility, assignments, feature, optional drops and palette."""

    allowed_kinds: tuple[SectionKind, ...] | None = None
    forbidden: tuple[str, ...] = ()
    assignments: tuple[str, ...] = ()
    featured_source: str | None = None
    optional: tuple[str, ...] = ()
    palette_from: str | None = None
    obligations: tuple[SectionObligation, ...] = ()
    require: tuple[SectionRequirement, ...] = ()


class SectionTypeRoles(CuratedModel):
    """The style type roles this section sets its material in; every role must exist."""

    kicker: str = "label"
    title: str = "feature-title"
    heading: str = "heading"
    deck: str = "deck"
    meta: str = "meta"
    body: str = "body"
    track: str = "row-title"
    credit: str = "meta"
    colophon: str = "meta"


class SectionLayout(CuratedModel):
    """The designer values one section layout reads, in page pixels and shares."""

    gap_px: int = Field(default=18, ge=0, le=240)
    block_gap_px: int = Field(default=22, ge=0, le=240)
    paragraph_gap_px: int = Field(default=10, ge=0, le=120)
    caption_gap_px: int = Field(default=6, ge=0, le=80)
    credit_gap_px: int = Field(default=2, ge=0, le=80)
    picture_width_share: float = Field(default=0.82, gt=0.0, le=1.0)
    picture_height_share: float = Field(default=0.46, gt=0.0, le=1.0)
    band_width_share: float = Field(default=1.0, gt=0.0, le=1.0)
    band_height_share: float = Field(default=0.34, gt=0.0, le=1.0)
    cover_width_share: float = Field(default=0.36, gt=0.0, le=1.0)
    cover_height_share: float = Field(default=0.28, gt=0.0, le=1.0)
    seed_jitter_px: int = Field(default=6, ge=0, le=48)
    body_columns: int = Field(default=2, ge=1, le=4)
    timeline_pad_px: int = Field(default=10, ge=0, le=80)
    timeline_dot_px: int = Field(default=4, ge=2, le=20)
    timeline_gap_px: int = Field(default=10, ge=0, le=100)
    timeline_label_gap_px: int = Field(default=6, ge=0, le=60)
    track_columns: int = Field(default=2, ge=1, le=4)
    track_gap_px: int = Field(default=14, ge=0, le=80)


class PaletteTargets(CuratedModel):
    """Contrast floors the content-derived palette must clear on the page paper."""

    ink: float = Field(default=7.0, ge=1.0, le=21.0)
    soft: float = Field(default=4.5, ge=1.0, le=21.0)
    accent: float = Field(default=4.5, ge=1.0, le=21.0)
    paper_tint: float = Field(default=0.08, ge=0.0, le=0.35)


class SectionContract(CuratedModel):
    """The data a section pack ships: forms, ordering, obligations and designer values."""

    schema_version: str = SCHEMA_VERSION
    forms: tuple[FormName, ...] = ("plate_hero", "band_hero", "essay_lead")
    emphasis_forms: dict[str, tuple[FormName, ...]] = Field(default_factory=dict)
    reading_order: tuple[SectionKind, ...] = ("release", "article", "image", "events")
    layout: SectionLayout = Field(default_factory=SectionLayout)
    palette_targets: PaletteTargets = Field(default_factory=PaletteTargets)
    type_roles: SectionTypeRoles = Field(default_factory=SectionTypeRoles)
    allow_cutout: bool = False
    obligations: tuple[SectionObligation, ...] = ()

    @model_validator(mode="after")
    def _forms_and_orders_are_not_empty(self) -> SectionContract:
        if not self.forms:
            raise ValueError("a section contract states at least one form")
        if set(self.reading_order) != set(get_args(SectionKind)):
            raise ValueError("reading_order names every source kind once")
        return self

    def forms_for(self, emphasis: str) -> tuple[FormName, ...]:
        """The form preference an emphasis selects, else the contract's own order."""
        return self.emphasis_forms.get(emphasis, self.forms)


class SectionInput(CuratedModel):
    """One section request: its identity, intent, mode, seed and source offers."""

    id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_-]*$")
    name: str = Field(min_length=1)
    date: str | None = None
    intent: SectionIntent = Field(default_factory=SectionIntent)
    mode: SectionMode = "derived"
    seed: int = 0
    constraints: SectionConstraints = Field(default_factory=SectionConstraints)
    reading_order: tuple[str, ...] = ()
    form_preference: tuple[FormName, ...] | None = None
    sources: tuple[SectionOffer, ...] = Field(min_length=1)


class SectionPreview(CuratedModel):
    """The pack's preview fixture: the frames it asks and the section input it composes."""

    frames: tuple[str, ...] = Field(min_length=1)
    input: SectionInput


__all__ = [
    "SECTION_FILE",
    "FormName",
    "ObligationCode",
    "PaletteTargets",
    "SectionConstraints",
    "SectionContract",
    "SectionEvent",
    "SectionFacts",
    "SectionInput",
    "SectionIntent",
    "SectionKind",
    "SectionLayout",
    "SectionMode",
    "SectionObligation",
    "SectionOffer",
    "SectionPreview",
    "SectionRequirement",
    "SectionTypeRoles",
    "reason",
]
