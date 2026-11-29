"""Typed form routes: style-owned ids, ordered rules and closed paths (design §3.1).

A route chooses a form for one shape from typed facts. It never reaches into a
payload by attribute, never invents a value and never holds reason prose. The
one validation entry point lives in `editor.route`, which knows the desks and
the style's token ids; this module owns the records and the closed vocabulary.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CODE, CuratedModel, JsonScalar, Px
from .shapes import Shape

type FactPath = str
type FormId = str

#: The only paths a route may name. A dotted path resolves against this set; a
#: payload key is never a path, however convenient it would be.
FACT_PATHS = frozenset(
    {
        "shape",
        "entries",
        "entry.entry_id",
        "entry.series",
        "entry.series_id",
        "entry.episode",
        "entry.of",
        "entry.airs_at",
        "entry.picture",
        "entry.banner",
        "entry.colour",
        "entry.studio",
        "entry.titles",
        "body.kind",
        "body.text",
        "body.statement",
        "facts.title",
        "facts.lead_colour",
    }
)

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
    op: Literal["eq", "in", "gte", "lte", "present", "absent"]
    value: str | int | float | bool | None = None

    @model_validator(mode="after")
    def _value_matches_op(self) -> Self:
        """Presence carries no value; a comparison needs one."""
        if self.op in ("present", "absent") and self.value is not None:
            raise ValueError("a presence predicate carries no value")
        if self.op in ("eq", "in", "gte", "lte") and self.value is None:
            raise ValueError("a comparison predicate needs a scalar value")
        return self


class SlotBinding(CuratedModel):
    """Which stated fact fills which named slot, and how it is printed."""

    slot: str = Field(min_length=1)
    fact: FactPath
    format: Literal[
        "plain", "ordinal", "date", "zone_hour", "duration", "colour", "credit", "numeral"
    ]


class RungSpec(CuratedModel):
    """One band of the density ladder, as data the style owns."""

    min_entries: int = Field(ge=1)
    max_entries: int | None = Field(default=None, ge=1)
    form: FormId = Field(min_length=1, pattern=CODE)
    floor_px: dict[str, Px] = Field(default_factory=dict)
    band_sort: tuple[FactPath, ...] = ()

    @model_validator(mode="after")
    def _range_is_possible(self) -> Self:
        """An open range is last; a closed one holds at least one entry."""
        if self.max_entries is not None and self.max_entries < self.min_entries:
            raise ValueError("rung max is below its min")
        return self


class GrammarRefs(CuratedModel):
    """Five token ids. No inline recipe, no selected element, no `probe`."""

    plane: str = Field(pattern=CODE)
    fill: str = Field(pattern=CODE)
    scale: str = Field(pattern=CODE)
    palette_rule: str = Field(pattern=CODE)
    kicker_rule: str = Field(pattern=CODE)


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
