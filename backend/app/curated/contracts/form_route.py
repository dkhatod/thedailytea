"""Typed form routes: style-owned ids, ordered rules and closed paths (design §3.1).

A route chooses a form for one shape from typed facts. It never reaches into a
payload by attribute, never invents a value and never holds reason prose. The
one validation entry point lives in `editor.route`, which knows the desks and
the style's token ids; this module owns the records and the closed vocabulary.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from typing import Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, RootModel, ValidationInfo, model_validator

from .blocks import BodyBlock
from .common import CODE, CuratedModel, HexColour, InkSource, JsonScalar, Px, Reason, Tone
from .facts import Entry, ItemFacts, When
from .picture_scale import PictureFit, PictureTreatment
from .shapes import Shape

type FactPath = str
type FormId = str


#: The measured picture facts a row may test through `facts.picture`: a nested typed
#: record, so a predicate reads the pixel truth instead of a second measurement.
PICTURE_PATHS = frozenset(
    {
        "facts.picture",
        "facts.picture.kind",
        "facts.picture.facts.affordance.usable_work_art",
        "facts.picture.facts.affordance.unmeasured_reason",
        "facts.picture.facts.capacity.px_w",
        "facts.picture.facts.capacity.px_h",
        "facts.picture.facts.capacity.shape.aspect",
        "facts.picture.facts.capacity.sharpness",
        "facts.picture.facts.capacity.contrast",
        "facts.picture.facts.capacity.focus",
        "facts.picture.facts.capacity.subject",
        "facts.picture.facts.capacity.subject.box",
        "facts.picture.facts.capacity.subject.coverage",
        "facts.picture.facts.capacity.subject.count",
        "facts.picture.facts.capacity.animated",
        "facts.picture.facts.capacity.px_source",
        "facts.picture.facts.capacity.frame",
        "facts.picture.facts.capacity.bars",
        "facts.picture.facts.capacity.caption",
        "facts.picture.facts.capacity.caption_top",
        # The tones a picture lends a page (ADR-0113 §1, §3), for the treatment rows.
        "facts.picture.facts.palette.chroma",
        "facts.picture.facts.palette.vivid_share",
        "facts.picture.facts.palette.white_share",
        "facts.picture.facts.cutout.holds_px",
        "facts.picture.facts.cutout.kind",
        "facts.picture.facts.palette.sky_share",
        "facts.picture.caption",
    }
)


#: Paths a record may name that are **derived** from a coverage rather than being one of its
#: fields: the publisher names themselves, and how many of them there are. The count is a path
#: and not a magic op, so a claim that reads breadth says `gte` on an integer like any other
#: comparison (ADR-0134 §1.4).
COVERAGE_PATHS: frozenset[str] = frozenset({"facts.coverage.outlets", "facts.coverage.count"})


def _derived_fact_paths() -> frozenset[str]:
    """The typed fact models are the only path vocabulary a route may name."""
    return frozenset(
        {"shape", "entries"}
        | {f"entry.{name}" for name in Entry.model_fields}
        | {f"facts.{name}" for name in ItemFacts.model_fields}
        | {f"body.{name}" for name in BodyBlock.model_fields}
        | PICTURE_PATHS
        | COVERAGE_PATHS
    )


#: Derived, never hand-kept: a newly typed facet is routable on the next load.
FACT_PATHS = _derived_fact_paths()

#: Paths a consumer measures before a row may name them. A route never reads one;
#: a section, cover or eligibility record does. The measure is named once, here, so a
#: typo fails at load and a new measured capability is one row rather than a new branch.
MEASURED_PATHS: frozenset[str] = frozenset(
    {
        # flow/furniture/covers.py measures the day for the cover chooser.
        "plan.lead_present",
        "plan.printed_count",
        "plan.brief_count",
        "plan.desk_count",
        "plan.lead_kind",
        "plan.lead_picture",
        # flow/desk_compositions measures whether the night names a form direction for the
        # desk: a plate composes its boxes from that hand, so it has no page without one.
        "plan.form_direction",
    }
)

#: Every path a record row may name: a typed field or a measured capability.
ROW_PATHS = FACT_PATHS | MEASURED_PATHS

#: Every code a form decision may emit. The style owns each sentence; the
#: editor owns when the code is emitted. No new kind is added.
FORM_REASON_CODES = frozenset(
    {
        "route.selected",
        "route.rung",
        "route.band_full",
        "route.band_index",
        "route.frame_body",
        "route.fallback",
        "route.zone_default",
        "art.form_plane",
        "art.form_fill",
        "art.form_scale",
        "art.form_palette",
        "art.form_kicker",
        "art.no_art",
        "art.fill_fallback",
        "art.one_authority",
        "art.second_monumental",
        "art.second_crossing",
        "form.recipe_page",
        "crop.gave_back",
        "form.next_best_shape_after_photo",
        # The desk's shape chooser: which shape a separating fact earned, and the equality
        # default when no fact separated the rung's rows (D34, `RungSpec.shapes`).
        "shape.chosen",
        "shape.equal",
        "picture.upscaled_bounded",
        "picture.atmosphere",
        "composition.unaffordable",
    }
)


class FormRouteError(ValueError):
    """A route that cannot be honoured. The code and params are the whole claim."""

    def __init__(self, code: str, params: dict[str, JsonScalar]) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


class FormPredicate(CuratedModel):
    """One ordered test on a typed fact. `None` is never a reason param."""

    path: FactPath
    op: Literal["eq", "in", "has", "gte", "lte", "present", "absent"]
    value: str | int | float | bool | None = None

    @model_validator(mode="after")
    def _value_matches_op(self) -> Self:
        """Presence carries no value; a comparison needs one."""
        if self.op in ("present", "absent") and self.value is not None:
            raise ValueError("a presence predicate carries no value")
        if self.op in ("eq", "in", "has", "gte", "lte") and self.value is None:
            raise ValueError("a comparison predicate needs a scalar value")
        return self


class SlotBinding(CuratedModel):
    """Which stated fact fills which named slot, and how it is printed."""

    slot: str = Field(min_length=1)
    fact: FactPath
    format: Literal[
        "plain", "ordinal", "date", "zone_hour", "duration", "colour", "credit", "numeral"
    ]
    #: Which typed measure fills the slot, when the fact is a measure family.
    facet: str | None = None


class ShapeRule(CuratedModel):
    """A rung's alternative page shape, and the fact that earns it.

    `when` is a **separation**, not a filter: the shape is chosen when exactly one of the
    rung's bands states the fact. A fact every band states (two premieres, two drops)
    separates nothing, so the rung's own `composition` prints — when no fact separates two
    shows, equality is the honest claim (D34). The first rule that separates wins, so the
    style's own order is the order of preference.
    """

    composition: str = Field(min_length=1, pattern=CODE)
    when: tuple[FormPredicate, ...] = ()

    @model_validator(mode="after")
    def _a_shape_states_what_earns_it(self) -> Self:
        """A rule with no fact would win always: that shape is the rung's `composition`."""
        if not self.when:
            raise ValueError(
                "a shape rule states the fact that earns it; a shape that is always right "
                "is the rung's own composition"
            )
        return self


class RungSpec(CuratedModel):
    """One band of the density ladder, as data the style owns.

    `min_entries` is the count of whatever the route says it counts: entries or
    printed facts of its shape. The field keeps one name so every consumer reads
    the same record; the route names the authority.
    """

    min_entries: int = Field(ge=1)
    max_entries: int | None = Field(default=None, ge=1)
    form: FormId = Field(min_length=1, pattern=CODE)
    floor_px: dict[str, Px] = Field(default_factory=dict)
    band_sort: tuple[FactPath, ...] = ()
    #: The named block this rung composes, when it differs from the recipe lead.
    composition: str | None = None
    #: Whether this rung draws follower bands after its lead block.
    followers: bool = True
    #: The shapes a separating fact may earn this rung, best first (D34: a hero with a
    #: smaller second, and the equal diptych as the rung's own `composition`).
    shapes: tuple[ShapeRule, ...] = ()
    #: The fact a rung's bands are equal in when no rule can separate them (D34, 1 Dec):
    #: the diptych states `shape.equal` with this fact and `separating: 0` while hero2 waits
    #: for ADR-0114's candidates. A rung that states `shapes` names the fact on the rule.
    equal_fact: FactPath | None = None

    @model_validator(mode="after")
    def _range_is_possible(self) -> Self:
        """An open range is last; a closed one holds at least one entry."""
        if self.max_entries is not None and self.max_entries < self.min_entries:
            raise ValueError("rung max is below its min")
        return self

    @model_validator(mode="after")
    def _shapes_are_distinct(self) -> Self:
        """One rule per shape: a shape named twice states two different facts earn it."""
        named = [rule.composition for rule in self.shapes]
        if len(set(named)) != len(named):
            raise ValueError("a rung names one rule per shape")
        if self.composition in named:
            raise ValueError(
                "a rung's own `composition` is its equality default; a rule re-naming it "
                "would state a fact that changes nothing"
            )
        if self.equal_fact is not None and self.shapes:
            raise ValueError(
                "a rung that states shape rules names the separating fact on the rule, "
                "never twice (`equal_fact` is for a rung that states no rule)"
            )
        return self


class GrammarRefs(CuratedModel):
    """Five token ids. No inline recipe, no selected element, no `probe`."""

    plane: str = Field(pattern=CODE)
    fill: str = Field(pattern=CODE)
    scale: str = Field(pattern=CODE)
    palette_rule: str = Field(pattern=CODE)
    kicker_rule: str = Field(pattern=CODE)


class FormTokenCross(CuratedModel):
    """The role a style allows to cross; the editor selects the instance. (Lane 4.)"""

    element: str = Field(min_length=1)
    from_plane: str = Field(alias="from", min_length=1)
    to_plane: str = Field(alias="to", min_length=1)

    @model_validator(mode="after")
    def _element_is_a_role(self) -> Self:
        """A role is vocabulary; an instance id would be a second art authority."""
        if "." in self.element:
            raise ValueError(
                "a crossing names a role, not a selected instance; the editor picks the element"
            )
        return self


class FormTokenFallback(CuratedModel):
    """The stated fallback tone, edge and ink order, never a selected element.

    `ink` is the order a refused numeral fill tries the show's own measured colours in
    (`accent`, then its `ink`), with `paper` as the last resort. It is a style row so
    the choice is the designer's, not the composer's.
    """

    tone: Tone
    edge_px: float = Field(ge=0)
    ink: tuple[InkSource, ...] = ("paper",)
    #: The contrast a fallback ink must clear to print the show's colour as measured.
    #: A numeral is display type (WCAG large text = 3:1); below this the hue is lifted.
    display_floor: float = Field(default=3.0, ge=1.0, le=21.0)


class FormTokenValues(CuratedModel):
    """The values one form token states. A field absent here stays absent.

    A token names facts and values, never a monumental element or a chosen kicker:
    `editor.form_direction.reject_element_tokens` is the one guard on that boundary.
    The crossing's element is a plane parameter, not the monumental choice.
    """

    order: tuple[str, ...] | None = None
    cross: FormTokenCross | None = None
    source: FactPath | None = None
    colour: FactPath | None = None
    key: FactPath | None = None
    fallback: FormTokenFallback | None = None
    roles: tuple[str, ...] | None = None
    floor_px: dict[str, Px] = Field(default_factory=dict)
    contrast_floor: float | None = Field(default=None, ge=0)
    spread: float | None = Field(default=None, ge=0)
    vocabulary: tuple[str, ...] = ()
    #: Reader words for the rule's codes. A code is never printed on the page.
    labels: dict[str, str] = Field(default_factory=dict)
    art_area_pct: float | None = Field(default=None, ge=0, le=1)
    bleed: bool | None = None
    rhythm: tuple[str, ...] = ()
    max_bands: int | None = Field(default=None, ge=1)
    title_max_chars: int | None = Field(default=None, ge=1)
    night_from: FactPath | None = None
    feather_px: Px | None = None
    scrim_px: Px | None = None
    scrim_side: Literal["left", "right"] | None = None
    fit: PictureFit | None = None
    treatment: PictureTreatment | None = None
    #: The named cuts a composition sets: display, text and numeral.
    cuts: dict[str, str] = Field(default_factory=dict)
    #: Tracking and crossing values a layer reads, all stated here rather than in flow.
    display_tracking_px: float | None = None
    masthead_tracking_px: float | None = None
    desk_tracking_px: float | None = None
    desk_tracking_phone_px: float | None = None
    kicker_tracking_px: float | None = None
    numeral_tracking_ratio: float | None = None
    numeral_width_share: float | None = Field(default=None, gt=0, le=1)
    lead_height_share: float | None = Field(default=None, gt=0, le=1)
    #: A fixed signal colour replaces the day's own hue when a Look states one.
    fixed_colour: HexColour | None = None
    #: The one night chord this plane uses when the day's art states no hue.
    night_fallback: HexColour | None = None
    #: The least quiet share a measured region needs before a lockup may stand in it.
    min_quiet_share: float | None = Field(default=None, ge=0, le=1)
    #: Where a lockup stands inside its anchor box when no region qualifies.
    align_anchor: Literal["start", "center", "end"] | None = None
    limit_code: str | None = Field(default=None, pattern=CODE)

    @model_validator(mode="after")
    def _paths_are_typed(self) -> Self:
        """A stated fact path is one the closed allowlist resolves."""
        for path in (self.source, self.colour, self.key):
            if path is not None and path not in FACT_PATHS:
                raise ValueError(f"a form token names an untyped fact path: {path!r}")
        if len(set(self.rhythm)) < len(self.rhythm) - 1:
            raise ValueError("a rhythm vocabulary states no adjacent shape change")
        return self


class FormIds(RootModel[dict[str, FormTokenValues]]):
    """Typed form-token ids to their stated values, keyed by id.

    A route names one of these ids; a key that is not an id fails at load. The
    ids stay style data, so a copied style can rename them without a code change.
    """

    @model_validator(mode="after")
    def _ids_are_well_formed(self) -> Self:
        for token_id in self.root:
            if re.fullmatch(CODE, token_id) is None:
                raise ValueError(f"not a form token id: {token_id!r}")
        return self


class FormRoute(CuratedModel):
    """One style-owned route from a shape and typed facts to a form."""

    route_id: str = Field(min_length=1, pattern=CODE)
    shape: Shape
    desk_id: str = Field(min_length=1)
    form: FormId = Field(min_length=1, pattern=CODE)
    format: Literal["feature", "briefing", "agenda", "watch_grid", "digest"]
    head_block: str = Field(min_length=1)
    predicates: tuple[FormPredicate, ...] = ()
    rungs: tuple[RungSpec, ...] = ()
    slots: tuple[SlotBinding, ...] = ()
    grammar: GrammarRefs
    body_source: Literal["feature_cut", "frame_body", "none"] = "none"
    #: What the rungs count. An Anime band counts its entries; a Reading front
    #: counts the printed article facts, because articles state no entries.
    count_from: Literal["entries", "facts", "franchises"] = "entries"
    #: A recipe id from the style's `form_recipes`. Empty keeps the legacy drawer.
    drawer: str | None = Field(default=None, pattern=CODE)
    cut_role: Literal["lead", "featured", "none"] = "none"
    page_owner: Literal["one_feature", "shared", "none"] = "shared"
    #: Which part of the book this route owns; a closing page is data, not a branch.
    page_slot: Literal["body", "closing"] = "body"
    folio_label: str | None = None
    credit_label: str | None = None
    desk_label: str | None = None
    #: A style-stated preference the judge reads. It seeds no second chooser.
    preference: int = 0
    #: The kicker decision the editor evaluates; a token names the reader word.
    kicker_code: str | None = Field(default=None, pattern=CODE)
    kicker_predicate: FormPredicate | None = None


class RouteSelection(CuratedModel):
    """The route and rung the editor chose, with the reasons for both decisions.

    Flow reads `head_block`, `slots` and `band_sort` from this record; it never
    re-runs the predicates or counts the entries itself (amendment 15 §3).
    """

    route_id: str = Field(min_length=1, pattern=CODE)
    desk_id: str = Field(min_length=1)
    shape: Shape
    form: FormId = Field(min_length=1, pattern=CODE)
    rung: int = Field(ge=0)
    entries: int = Field(ge=1)
    min_entries: int = Field(ge=1)
    max_entries: int | None
    head_block: str = Field(min_length=1)
    #: The plane token id whose style values this selection reads.
    plane_token: str = ""
    slots: tuple[SlotBinding, ...]
    band_sort: tuple[FactPath, ...]
    floor_px: dict[str, Px]
    count_from: Literal["entries", "facts", "franchises"] = "entries"
    #: The named block the selected rung composes, when it states one.
    composition: str | None = None
    followers: bool = True
    drawer: str | None = Field(default=None, pattern=CODE)
    cut_role: Literal["lead", "featured", "none"] = "none"
    page_owner: Literal["one_feature", "shared", "none"] = "shared"
    page_slot: Literal["body", "closing"] = "body"
    folio_label: str | None = None
    credit_label: str | None = None
    desk_label: str | None = None
    preference: int = 0
    #: One band per canonical franchise, with the entry ids it owns, in source order.
    franchise_bands: tuple[tuple[str, tuple[str, ...]], ...] = ()
    reasons: tuple[Reason, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _both_decisions_have_reasons(self) -> Self:
        """An emitted route states why it won and why this rung holds it."""
        emitted = {reason.code for reason in self.reasons if reason.kind == "editor"}
        if not {"route.selected", "route.rung"} <= emitted:
            raise ValueError("a selection states route.selected and route.rung")
        return self


def resolve_fact(path: str, items: Sequence[ItemFacts], entries: Sequence[Entry]) -> object:
    """Resolve one allowlisted path against typed facts, never against a payload."""
    if path not in FACT_PATHS:
        raise FormRouteError("route.unknown_fact_path", {"path": path})
    if path == "entries":
        return list(entries)
    if path == "entry.measures":
        return [m for entry in entries for m in entry.measures]
    if path == "facts.measures":
        return list(items[0].measures) if items else []
    if path == "shape":
        return items[0].shape if items else None
    if path in COVERAGE_PATHS:
        coverage = items[0].coverage if items else None
        if coverage is None:
            return None
        if path == "facts.coverage.count":
            return len(coverage.outlets)
        return list(coverage.outlets)
    root, _, field = path.partition(".")
    if root == "entry":
        return [getattr(entry, field, None) for entry in entries]
    if root == "facts":
        # A typed record may nest (`facts.picture.facts.capacity.shape.aspect`): walk it,
        # and answer None the moment a step is absent, so a predicate never raises.
        return _walk(items[0], field.split(".")) if items else None
    if root == "body":
        return [getattr(block, field, None) for block in items[0].body] if items else []
    return None


def stated_instant(path: str, item: ItemFacts) -> datetime | None:
    """The instant a group fact states, on the clock the source states.

    `facts.when` is the typed record, not a bare instant: its `at` is when the source says the
    event starts and its `zone` is the venue's own clock. A day head prints that clock's day, so
    "doors at 23:30 in London" stays on its own date wherever the paper is composed. A group
    fact that states no instant (a channel, a tag) answers None and groups as it is.
    """
    value = resolve_fact(path, [item], tuple(item.entries))
    if isinstance(value, When):
        return _on_its_own_clock(value)
    return value if isinstance(value, datetime) else None


def _on_its_own_clock(when: When) -> datetime:
    """The instant read on the zone the source stated, or the instant itself when it named none."""
    if when.zone is None:
        return when.at
    try:
        return when.at.astimezone(ZoneInfo(when.zone))
    except (ZoneInfoNotFoundError, ValueError):
        return when.at


def _walk(value: object, steps: Sequence[str]) -> object:
    """Follow a dotted path through typed records, stopping at the first absent step."""
    for step in steps:
        if value is None:
            return None
        value = getattr(value, step, None)
    return value


def passes_predicate(predicate: FormPredicate, value: object) -> bool:
    """One typed predicate evaluator, shared by the validator and the composer."""
    if predicate.op == "has":
        # Exact membership in a stated list, never a substring. `in` stays the substring test
        # it has always been, so an existing row's meaning does not move under it
        # (ADR-0134 §1.2): `art` must not match `earth`, and a tuple must not match by repr.
        if not isinstance(value, (list, tuple, set, frozenset)):
            return False
        return any(one == predicate.value for one in value)
    values = value if isinstance(value, list) else [value]
    if predicate.op == "present":
        return bool(values) and all(one is not None for one in values)
    if predicate.op == "absent":
        return not values or all(one is None for one in values)
    wanted = predicate.value
    if predicate.op == "eq":
        return any(one == wanted for one in values)
    if predicate.op == "in":
        return any(str(wanted) in str(one) for one in values if one is not None)
    if predicate.op in ("gte", "lte"):
        for one in values:
            if (
                isinstance(one, (int, float))
                and isinstance(wanted, (int, float))
                and (one >= wanted if predicate.op == "gte" else one <= wanted)
            ):
                return True
    return False


def form_routes_with_known_tokens(
    routes: tuple[FormRoute, ...], info: ValidationInfo
) -> tuple[FormRoute, ...]:
    """Refuse a route whose grammar names a token id the sheet does not hold."""
    tokens = info.data.get("tokens")
    if tokens is None:
        return routes
    known = tokens.form.root
    for route in routes:
        for field, token_id in route.grammar.model_dump().items():
            if token_id not in known:
                raise ValueError(
                    f"form route {route.route_id} names unknown {field} token {token_id!r}"
                )
    return routes
