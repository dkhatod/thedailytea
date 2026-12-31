"""Typed contract for one procedural section: offers, request, forms and obligations.

A section is composed through the composition pack front door: the pack ships a
`section.json` row (this contract), style rows it adds, and a preview fixture
(`SectionPreview`) naming offers and the section request. Source/material kinds are
open strings supplied by plugins; routing and block selection use declared capabilities
mapped by the pack contract to the engine's block procedures. The composer resolves the
request into source-kind-pure atomic blocks, measures them in the existing style's
frames, and emits a standard `PagePlan`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, cast

from pydantic import Field, field_validator, model_validator

from .blocks import Picture
from .common import SCHEMA_VERSION, CuratedModel, Reason
from .ordered_rows import OrderedRow
from .presentation import SectionPresentation

SECTION_FILE = "section.json"

MaterialKind = str
SectionMode = Literal["derived", "arranged"]
FormName = Literal["plate_hero", "band_hero", "essay_lead"]
BlockForm = Literal["ordered_rows", "prose", "picture", "start_times"]
ObligationCode = Literal["atomic", "before", "together", "subordinate", "protected"]

KINDS = {
    "section": "editor",
    "constraint": "editor",
    "source": "facts",
    "palette": "art",
    "rendition": "material",
    "clip": "layout",
}


def reason(code: str, family: str = "layout", /, **params: str | int | float | bool) -> Reason:
    """One structured reason from scalar params, never prose."""
    return Reason(kind=cast(Any, KINDS.get(family, family)), code=code, params=params)


class SectionEvent(CuratedModel):
    """One stated event: aware ISO start, optional stated end, venue, body and credits."""

    id: str = ""
    label: str = ""
    at: str = ""
    end: str = ""
    venue: str = ""
    body: str = ""
    credits: tuple[str, ...] = ()


class SectionFacts(CuratedModel):
    """Generic material facts; a block procedure validates the facts it needs."""

    title: str | None = None
    meta: tuple[str, ...] = ()
    deck: str | None = None
    byline: str | None = None
    reading_minutes: int | None = Field(default=None, ge=1)
    body: tuple[str, ...] = ()
    rows: tuple[OrderedRow, ...] = ()
    rows_complete: bool = False
    credits: tuple[str, ...] = ()
    caption: str | None = None
    credit: str | None = None
    alt: str | None = None
    zone: str | None = None
    events: tuple[SectionEvent, ...] = ()


class SectionOffer(CuratedModel):
    """One material offer from any source plugin; kind is open, routing uses capabilities."""

    id: str = Field(min_length=1, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    kind: MaterialKind = Field(min_length=1, pattern=r"^[a-z][a-z0-9_.-]*$")
    capabilities: tuple[str, ...] = Field(min_length=1)
    priority: int = 99
    facts: SectionFacts
    picture: Picture | None = None
    credit: str | None = None
    published_at: str | None = None
    source_key: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,31}$")
    item_id: str | None = None
    item_version_id: str | None = None

    @property
    def source(self) -> str:
        """The stable source key this material came from, else the offer id."""
        return self.source_key or self.id

    @field_validator("published_at")
    @classmethod
    def _published_is_aware(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("published_at is not an ISO-8601 instant") from error
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("published_at states an aware instant")
        return value


class SectionIntent(CuratedModel):
    """What the editor asks the section to do; data names the form preference it selects."""

    emphasis: str = Field(default="image_first", pattern=r"^[a-z][a-z0-9_]*$")


class SectionObligation(CuratedModel):
    """One hard relationship the emitted primitives must hold.

    `a` and `b` name a source id or a `<block_form>:<part>` reference (for example
    `ordered_rows:tracklist`), resolved against every source rendered by that block form.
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
    """The editorial request: capability eligibility, assignments, feature, optional and palette."""

    allowed_capabilities: tuple[str, ...] | None = None
    required_capabilities: tuple[str, ...] = ()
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
    """The data a section pack ships: capability blocks, forms, ordering and obligations."""

    schema_version: str = SCHEMA_VERSION
    forms: tuple[FormName, ...] = ("plate_hero", "band_hero", "essay_lead")
    emphasis_forms: dict[str, tuple[FormName, ...]] = Field(default_factory=dict)
    capability_blocks: dict[str, BlockForm] = Field(min_length=1)
    capability_scores: dict[str, int] = Field(default_factory=dict)
    reading_order: tuple[str, ...] = ()
    layout: SectionLayout = Field(default_factory=SectionLayout)
    palette_targets: PaletteTargets = Field(default_factory=PaletteTargets)
    type_roles: SectionTypeRoles = Field(default_factory=SectionTypeRoles)
    presentation: SectionPresentation | None = None
    allow_cutout: bool = False
    obligations: tuple[SectionObligation, ...] = ()

    @model_validator(mode="after")
    def _forms_are_not_empty(self) -> SectionContract:
        if not self.forms:
            raise ValueError("a section contract states at least one form")
        return self

    def forms_for(self, emphasis: str) -> tuple[FormName, ...]:
        """The form preference an emphasis selects, else the contract's own order."""
        return self.emphasis_forms.get(emphasis, self.forms)


class SectionComposerRecord(CuratedModel):
    schema_version: str = SCHEMA_VERSION
    section_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    style_name: str = Field(min_length=1)
    style_version: str = Field(min_length=1)
    pack_id: str | None = None
    pack_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    contract_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    offers_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    identity_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")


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
    graph: SectionGraph | None = None
    sources: tuple[SectionOffer, ...] = Field(min_length=1)


RelationCode = Literal[
    "atomic",
    "before",
    "together",
    "subordinate",
    "protected",
    "cohesive_group",
    "same_capability",
]


class SectionGroup(CuratedModel):
    """One named set of material offers the graph keeps together."""

    id: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_-]*$")
    kind: str = Field(min_length=1, pattern=r"^[a-z][a-z0-9_.-]*$")
    members: tuple[str, ...] = Field(min_length=1)
    atomic: bool = True

    @model_validator(mode="after")
    def _members_are_distinct(self) -> SectionGroup:
        if len(set(self.members)) != len(self.members):
            raise ValueError("a group names each member once")
        return self


class SectionRelation(CuratedModel):
    """One typed relationship between offers, groups or block parts."""

    code: RelationCode
    a: str = ""
    b: str = ""
    min_gap_px: int = Field(default=0, ge=0)
    max_gap_px: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _refs_match_code(self) -> SectionRelation:
        if self.code == "cohesive_group":
            if not self.a or self.b:
                raise ValueError("a cohesive_group relation names one group in a")
        elif not self.a or not self.b:
            raise ValueError(f"a {self.code} relation names two refs in a and b")
        if self.code in ("together", "subordinate") and self.max_gap_px is None:
            raise ValueError(f"a {self.code} relation states max_gap_px")
        return self


class SectionGraph(CuratedModel):
    """Optional groups and relations a request carries; empty preserves behavior."""

    groups: tuple[SectionGroup, ...] = ()
    relations: tuple[SectionRelation, ...] = ()

    @model_validator(mode="after")
    def _group_ids_are_distinct(self) -> SectionGraph:
        ids = [group.id for group in self.groups]
        if len(set(ids)) != len(ids):
            raise ValueError("a graph names each group once")
        return self


class SectionPreview(CuratedModel):
    """The pack's preview fixture: the frames it asks and the section input it composes."""

    frames: tuple[str, ...] = Field(min_length=1)
    input: SectionInput


__all__ = [
    "SECTION_FILE",
    "BlockForm",
    "FormName",
    "MaterialKind",
    "ObligationCode",
    "PaletteTargets",
    "RelationCode",
    "SectionComposerRecord",
    "SectionConstraints",
    "SectionContract",
    "SectionEvent",
    "SectionFacts",
    "SectionGraph",
    "SectionGroup",
    "SectionInput",
    "SectionIntent",
    "SectionLayout",
    "SectionMode",
    "SectionObligation",
    "SectionOffer",
    "SectionPreview",
    "SectionRelation",
    "SectionRequirement",
    "SectionTypeRoles",
    "reason",
]
