"""The five capability records on `ArtDirection.forms` (design §3.3).

Amendment 11 owns art. These records are its form-level extension: the editor
decides once from typed facts, flow compiles the result to existing primitives,
and a style token states values only. `probe` is a check contract elsewhere, not
a sixth record here.
"""

from __future__ import annotations

from itertools import pairwise
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CODE, CuratedModel, InkSource, Px, Reason
from .form_route import FACT_PATHS, FactPath, FormId, FormPredicate
from .picture_scale import PictureFit, PictureTreatment

type Plane = Literal["atmosphere", "art", "type"]

PLANES: tuple[Plane, ...] = ("atmosphere", "art", "type")
#: The emitted elements a monumental mark or a crossing may name. A new element
#: is added here with its renderer mark; a token cannot name one on its own.
FORM_ELEMENTS = frozenset({"title", "episode.numeral", "picture.lead", "band.rule", "kicker"})
#: The reason a form must emit for each capability decision, in decision order.
CAPABILITY_CODES: tuple[str, ...] = (
    "art.form_plane",
    "art.form_fill",
    "art.form_scale",
    "art.form_palette",
    "art.form_kicker",
)


class PlaneCross(CuratedModel):
    """The one allowed crossing: a style role and the instance the editor chose."""

    element: str = Field(min_length=1, description="The selected emitted element.")
    role: str = Field(default="", description="The style role the crossing was allowed to use.")
    from_plane: Plane
    to_plane: Plane


class PlaneRule(CuratedModel):
    """Layer order, one crossing, and the art-ground values principles 7 and 8 state.

    `art_area_pct` and `bleed` carry immersion (method §12 principle 8): the art is the
    ground. `rhythm` carries principle 7: the shapes the style allows for adjacent bands,
    chosen here from each entry's stated art and weight. Both are values; no renderer
    branch reads a form id.
    """

    order: tuple[Plane, ...]
    cross: PlaneCross | None = None
    source: FactPath | None = None
    fit: PictureFit | None = None
    treatment: PictureTreatment | None = None
    floor_px: dict[str, int] = Field(default_factory=dict)
    art_area_pct: float = Field(ge=0, le=1)
    bleed: bool
    rhythm: tuple[str, ...]

    @model_validator(mode="after")
    def _ordered_planes(self) -> Self:
        """An empty, repeated or unordered layer list states no plane order."""
        if self.source is not None and self.source not in FACT_PATHS:
            raise ValueError("plane names a path the typed facts lack")
        if tuple(self.order) != PLANES:
            raise ValueError("plane order must state each plane once, in order")
        cross = self.cross
        if cross is not None:
            if cross.from_plane not in self.order or cross.to_plane not in self.order:
                raise ValueError("a crossing names a plane the order lacks")
            if cross.element not in FORM_ELEMENTS:
                raise ValueError("a crossing names an element no form emits")
        if any(one == other for one, other in pairwise(self.rhythm)):
            raise ValueError("rhythm repeats an adjacent band shape")
        return self


class FillFallback(CuratedModel):
    """The honest fallback when a stated picture is absent, or cannot be filled."""

    tone: Literal["chalk", "ink", "gold"]
    edge_px: float = Field(ge=0)
    #: The order a refused fill tries the show's own measured colours in, then paper.
    ink: tuple[InkSource, ...] = ("paper",)
    #: The contrast a numeral's fallback ink must clear to print as measured (display type).
    display_floor: float = Field(default=3.0, ge=1.0, le=21.0)


class FillRule(CuratedModel):
    """A stated picture, its stated colour where one exists, and the fallback."""

    source: FactPath
    colour: FactPath | None = None
    fallback: FillFallback
    treatment: PictureTreatment | None = None

    @model_validator(mode="after")
    def _stated_paths(self) -> Self:
        """A fill reads typed facts only."""
        colour = self.colour
        if self.source not in FACT_PATHS or (colour is not None and colour not in FACT_PATHS):
            raise ValueError("fill names a path the typed facts lack")
        return self


class ScaleRule(CuratedModel):
    """One monumental element, the small roles and their floors."""

    roles: tuple[Literal["display", "small"], ...]
    monumental: str
    floor_px: dict[str, Px]
    monumental_role: Literal["display", "small"] = "display"

    @model_validator(mode="after")
    def _one_monument(self) -> Self:
        """Two roles and one emitted element: no second monumental by data."""
        if tuple(self.roles) != ("display", "small"):
            raise ValueError("scale states exactly the display and small roles")
        if self.monumental not in FORM_ELEMENTS:
            raise ValueError("a monumental element must be one the form emits")
        if not self.floor_px:
            raise ValueError("scale states no floor")
        return self


class PaletteRule(CuratedModel):
    """A hero's stated palette, tempered against the grounds it prints on."""

    key: FactPath
    ground_from: Literal["hero", "look"]
    accent_from: Literal["hero", "look"]
    contrast_floor: float = Field(ge=0)
    spread: float = Field(ge=0, le=1)
    night_from: FactPath | None = None
    feather_px: int = Field(default=64, ge=0, le=120)
    scrim_px: int = Field(default=260, ge=0)
    scrim_side: Literal["left", "right"] = "left"

    @model_validator(mode="after")
    def _stated_key(self) -> Self:
        """A palette takes its key from typed facts, never from a payload."""
        if self.key not in FACT_PATHS:
            raise ValueError("palette names a path the typed facts lack")
        if self.night_from is not None and self.night_from not in FACT_PATHS:
            raise ValueError("palette names a night source the typed facts lack")
        return self


class KickerRule(CuratedModel):
    """One vocabulary code, chosen by a typed predicate, or a limit code."""

    vocabulary: tuple[str, ...] = Field(min_length=1)
    predicate: FormPredicate
    code: str = Field(pattern=CODE)

    @model_validator(mode="after")
    def _code_is_in_vocabulary(self) -> Self:
        """A kicker is a stated word or a named limit, never dev prose."""
        if self.code not in self.vocabulary and not self.code.startswith("limit."):
            raise ValueError("kicker code is outside its vocabulary")
        return self


class FormDirection(CuratedModel):
    """One selected route's five decisions, with one reason per decision."""

    route_id: str = Field(min_length=1, pattern=CODE)
    form: FormId = Field(min_length=1, pattern=CODE)
    plane: PlaneRule
    fill: FillRule
    scale: ScaleRule
    palette: PaletteRule
    kicker: KickerRule
    reasons: tuple[Reason, ...] = ()

    def missing_reasons(self) -> tuple[str, ...]:
        """Capability codes no `art` reason states, in decision order."""
        emitted = {reason.code for reason in self.reasons if reason.kind == "art"}
        return tuple(code for code in CAPABILITY_CODES if code not in emitted)


__all__ = [
    "CAPABILITY_CODES",
    "FORM_ELEMENTS",
    "FillFallback",
    "FillRule",
    "FormDirection",
    "KickerRule",
    "PaletteRule",
    "PlaneCross",
    "PlaneRule",
    "ScaleRule",
]
