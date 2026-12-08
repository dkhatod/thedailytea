"""The drawing vocabulary: what a page may say about the marks it draws (ADR-0122).

One responsibility: the typed records of the general drawing language the reader draws — a
shape in a primitive's own box, a transform with its stated axis-aligned bounds, a clip (by a
shape, by a picture's subject mask, or by a matting model's cut-out), a tone filter — plus the
row-shaped forms the style states, where a colour is a palette slot and never a hex.

Why a separate module: `page_plan.py` is the display list and is near its size ceiling; these
records are vocabulary, not placement. The plan re-exports nothing: a caller imports the field
models from here, as it imports `palette` types from `page_plan`.

The law this module encodes (ADR-0122, art-direction §2):
- the plan states resolved values, the reader draws them and measures nothing;
- a style row names a palette **tone**, never a hex: the plan resolves the tone to a colour so
  the lineage check can trace it (ADR-0088 §6c, ADR-0113);
- a transform states the box it occupies **after** it (ADR-0117 keeps measuring it);
- a mask states its model and the print size it holds: a clip above that size is refused by
  the composer with `clip.mask_too_small`, never printed soft and silent (ADR-0122 item 9).
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .common import CuratedModel, HexColour, Px, Tone

#: A share of a box, or of a colour's strength: 0 is none, 1 is all.
Share = Annotated[float, Field(ge=0.0, le=1.0)]

#: One point in a primitive's own box, in px from its top-left.
Point = tuple[float, float]

#: How a printed layer's ink combines with the ink under it. Two behaviours, named as the press
#: names them: `normal` is a **knockout** (the top ink replaces the bottom), `multiply` is an
#: **overprint** (the two inks multiply). A screen or an overlay models light, not ink, so a plan
#: cannot state one: the reader's default is knockout and every other value is refused here.
Blend = Literal["normal", "multiply"]

#: The closed set of tone treatments (ADR-0122 item 5): every one takes its inks from the
#: picture's measured palette, so no treatment invents a colour.
FilterKind = Literal["duotone", "screentone", "one_colour", "noise"]

#: What a clip is cut by. `shape` is a mark stated on the clip; `mask` is a picture's own
#: subject mask carried by the plan; `cutout` is a matting model's alpha offer (MK1).
ClipBy = Literal["shape", "mask", "cutout"]

#: The mark a data series is drawn as. `ring` is the vinyl's groove, `bar` a chart's bar,
#: `tick` a dial's graduation (showcases b and d of ADR-0122's proof).
SeriesMark = Literal["ring", "bar", "tick"]


class TransformRow(CuratedModel):
    """A rotation and a skew about a stated origin, as the style states them.

    A style has no box when it states the row, so the plan's `Transform` adds the bounds the
    composer measured (ADR-0122 item 2: a transformed primitive still states its box, so the
    invariants keep measuring it).
    """

    rotate_deg: float = Field(default=0.0, ge=-360.0, le=360.0)
    skew_x_deg: float = Field(default=0.0, ge=-80.0, le=80.0)
    skew_y_deg: float = Field(default=0.0, ge=-80.0, le=80.0)
    origin: Point = Field(
        default=(0.5, 0.5),
        description="Where the transform turns, as a share of the primitive's own box.",
    )

    @model_validator(mode="after")
    def _an_angle_is_stated(self) -> Self:
        """One rule: a transform states an angle, or it is not a transform."""
        if not (self.rotate_deg or self.skew_x_deg or self.skew_y_deg):
            raise ValueError("a transform states a rotation or a skew")
        for share in self.origin:
            if not 0.0 <= share <= 1.0:
                raise ValueError("a transform's origin is a share of the box")
        return self


class Transform(TransformRow):
    """A transformed primitive's own box: the angles, the origin, and the bounds after them."""

    bounds_px: tuple[Px, Px, Annotated[int, Field(gt=0)], Annotated[int, Field(gt=0)]] = Field(
        description=(
            "The axis-aligned box `(x, y, w, h)` the transformed drawing occupies: the one box "
            "every invariant measures (ADR-0117), so a rotation never hides art from a check."
        )
    )


class ShapeGeometry(CuratedModel):
    """One mark in a shape primitive's own box: a path, a circle, an arc or a polygon.

    Coordinates are px from the primitive's top-left, so the reader resolves no scale. A mark
    fills with a palette tone or a measured hex, strokes with the same, and states its stroke
    width: a stroke with no width and a width with no stroke are both refused here.
    """

    kind: Literal["path", "circle", "arc", "polygon"]
    #: A path's SVG `d`, in the primitive's own pixels.
    d: str | None = Field(default=None, min_length=1)
    #: A circle's or an arc's centre and radius, in the primitive's own pixels.
    cx: float | None = None
    cy: float | None = None
    r: float | None = Field(default=None, gt=0)
    #: An arc's start and its sweep, in degrees, drawn clockwise from 3 o'clock.
    start_deg: float | None = Field(default=None, ge=-360.0, le=360.0)
    sweep_deg: float | None = Field(default=None, gt=-360.0, le=360.0)
    #: A polygon's own corners, at least three.
    points: tuple[Point, ...] = ()
    #: The palette slot a mark fills in, and the measured tone when a picture lent it.
    fill: Tone | None = None
    fill_hex: HexColour | None = None
    stroke: Tone | None = None
    stroke_hex: HexColour | None = None
    stroke_px: float = Field(default=0.0, ge=0.0)
    opacity: Share | None = None

    @model_validator(mode="after")
    def _one_kind_states_its_fields(self) -> Self:
        """One rule: a mark's kind owns its coordinates; the others are absent."""
        if self.kind == "path" and not self.d:
            raise ValueError("a path mark states `d`")
        round_mark = self.cx is None or self.cy is None or self.r is None
        if self.kind in ("circle", "arc") and round_mark:
            raise ValueError(f"a {self.kind} mark states `cx`, `cy` and `r`")
        if self.kind == "arc" and (self.start_deg is None or self.sweep_deg is None):
            raise ValueError("an arc states its `start_deg` and `sweep_deg`")
        if self.kind == "polygon" and len(self.points) < 3:
            raise ValueError("a polygon states at least three points")
        if self.kind == "polygon" and (self.d or self.cx is not None or self.r is not None):
            raise ValueError("a polygon states `points` alone")
        if self.kind == "path" and (self.cx is not None or self.points):
            raise ValueError("a path states `d` alone")
        if self.kind == "circle" and (self.d or self.points or self.start_deg is not None):
            raise ValueError("a circle states `cx`, `cy` and `r` alone")
        if self.kind == "arc" and (self.d or self.points or self.cy is None):
            raise ValueError("an arc states its centre, radius and sweep alone")
        return self

    @model_validator(mode="after")
    def _an_ink_is_stated_once(self) -> Self:
        """One rule: a colour is a slot or a measured tone, never both; a stroke has a width."""
        if self.fill is not None and self.fill_hex is not None:
            raise ValueError("a mark fills with a tone or a hex, not both")
        if self.stroke is not None and self.stroke_hex is not None:
            raise ValueError("a mark strokes with a tone or a hex, not both")
        stroked = self.stroke is not None or self.stroke_hex is not None
        if stroked and self.stroke_px <= 0:
            raise ValueError("a stroked mark states its `stroke_px`")
        if not stroked and self.stroke_px > 0:
            raise ValueError("a `stroke_px` needs a stroke")
        if self.fill is None and self.fill_hex is None and not stroked:
            raise ValueError("a mark fills or strokes: an invisible mark is not drawn")
        return self


class Clip(CuratedModel):
    """What cuts a primitive's drawing, stated by the plan: a shape, a mask, or a cut-out.

    The mask is a picture's own subject mask (`contracts/picture_facts.PictureSubject.mask`):
    a small PNG the plan carries, so the reader resolves no facts. A cut-out is a matting
    model's alpha offer (`PictureFacts.cutout`). Both state the print size their edge holds;
    a bigger clip is refused by the composer with `clip.mask_too_small {holds_px, need_px}`.
    """

    shape: ShapeGeometry | None = None
    #: The subject mask, base64 PNG, exactly as the picture's facts state it.
    mask: str | None = Field(default=None, min_length=1)
    mask_columns: int | None = Field(default=None, ge=1)
    mask_model: str | None = Field(default=None, min_length=1)
    #: The cut-out offer's url: an image whose alpha is the figure.
    cutout_src: str | None = Field(default=None, min_length=1)
    cutout_model: str | None = Field(default=None, min_length=1)
    #: The widest size (px) the cut edge prints clean at. A bigger clip is refused, never soft.
    holds_px: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _one_cut_is_stated(self) -> Self:
        """One rule: a clip cuts by one thing, and states what its hold needs."""
        stated = sum((self.shape is not None, self.mask is not None, self.cutout_src is not None))
        if stated != 1:
            raise ValueError("a clip cuts by one shape, one mask or one cut-out")
        if self.mask is not None and (
            self.mask_columns is None or self.mask_model is None or self.holds_px is None
        ):
            raise ValueError("a mask clip states its columns, its model and its hold size")
        if self.cutout_src is not None and (self.cutout_model is None or self.holds_px is None):
            raise ValueError("a cut-out clip states its model and its hold size")
        if self.shape is not None and self.holds_px is not None:
            raise ValueError("a shape clip states no hold size: only a mask has an edge size")
        return self

    @property
    def by(self) -> ClipBy:
        """What this clip is cut by, for the composer and a critic to name."""
        if self.shape is not None:
            return "shape"
        if self.cutout_src is not None:
            return "cutout"
        return "mask"


class ClipRow(CuratedModel):
    """A style row's clip: what to cut by, and the shape when the row states one.

    The mask and the cut-out are facts of the picture on the page, so a style row names the
    kind and the composer resolves the bytes, the model and the hold size from the offer.
    """

    by: ClipBy
    shape: ShapeGeometry | None = None

    @model_validator(mode="after")
    def _a_shape_is_stated_when_cut_by_one(self) -> Self:
        if (self.shape is not None) != (self.by == "shape"):
            raise ValueError("a clip row states a shape exactly when it cuts by one")
        return self


class Filter(CuratedModel):
    """One tone treatment, taking its inks from the picture's own measured palette.

    A style row states palette slots; the plan states the resolved hexes, so the lineage check
    can trace every printed tone (art-direction §2). `screentone` states a print screen: its
    cell in px and its angle, so two editions' dots are the same dots.
    """

    kind: FilterKind
    dark: Tone | None = None
    light: Tone | None = None
    ink: Tone | None = None
    dark_hex: HexColour | None = None
    light_hex: HexColour | None = None
    ink_hex: HexColour | None = None
    pitch_px: float | None = Field(default=None, gt=0)
    angle_deg: float = Field(default=45.0, ge=0.0, le=180.0)
    alpha: Share | None = Field(
        default=None,
        description=(
            "A grain's strength, as the share of the art's own tone it adds: `noise` alone. "
            "None takes the reader's shipped default, so a page that states nothing is the "
            "page it always was. A photograph that already carries its own screen wants a "
            "weaker grain than a clean one; the value is a designer's row, not a constant."
        ),
    )

    @model_validator(mode="after")
    def _one_treatment_states_its_inks(self) -> Self:
        """One rule: each treatment states exactly the inks it maps, and never a slot and a hex."""
        inks = (
            (self.dark, self.dark_hex),
            (self.light, self.light_hex),
            (self.ink, self.ink_hex),
        )
        for slot, hexed in inks:
            if slot is not None and hexed is not None:
                raise ValueError("a filter states a tone or a hex, not both")
        if self.kind == "duotone":
            if (self.dark or self.dark_hex) is None or (self.light or self.light_hex) is None:
                raise ValueError("a duotone states two inks: `dark` and `light`")
            if self.ink or self.ink_hex or self.pitch_px:
                raise ValueError("a duotone states two inks and no screen")
        elif self.kind == "one_colour":
            if (self.ink or self.ink_hex) is None:
                raise ValueError("a one-colour treatment states its `ink`")
            if self.dark or self.dark_hex or self.light or self.light_hex or self.pitch_px:
                raise ValueError("a one-colour treatment states one ink and no screen")
        elif self.kind == "noise":
            # Film grain: one ink, its own scale, isotropic. No screen angle.
            if (self.ink or self.ink_hex) is None or self.pitch_px is None:
                raise ValueError("a noise treatment states its `ink` and its `pitch_px`")
            if self.dark or self.dark_hex or self.light or self.light_hex:
                raise ValueError("a noise treatment states one ink")
        else:
            if (self.ink or self.ink_hex) is None or self.pitch_px is None:
                raise ValueError("a screentone states its `ink` and its `pitch_px`")
            if self.dark or self.dark_hex or self.light or self.light_hex:
                raise ValueError("a screentone states one ink")
        if self.alpha is not None and self.kind != "noise":
            raise ValueError("a filter states `alpha` only as a grain's strength")
        return self


class ShapeSeries(CuratedModel):
    """A data list drawn as marks: the vinyl's grooves, a chart's bars, a dial's ticks.

    The values are facts, never numbers written for a page: an item's rows' measures by code
    (`Measure.code`, the Listening durations) or its stated metrics by name (`Metric.metric`,
    the colophon's desk counts). The geometry is style data, so a second consumer states its
    own rows and this procedure is not written again (ADR-0122 item 7, PIONEER law 3).
    """

    source: Literal["entries", "metrics"] = "entries"
    code: str | None = Field(
        default=None,
        description="The `Measure.code` on each row, or the `Metric.metric` name, to read.",
    )
    mark: SeriesMark = "ring"
    start_px: float = Field(default=0.0, ge=0.0, description="The first mark's radius or length.")
    step_px: float = Field(default=10.0, gt=0, description="The room one value's unit gets.")
    max_px: float | None = Field(default=None, gt=0)
    stroke_px: float = Field(default=1.0, gt=0)
    gap_px: float = Field(default=0.0, ge=0)
    reverse: bool = False

    @model_validator(mode="after")
    def _a_source_names_what_it_reads(self) -> Self:
        """One rule: a series names the measure or metric it draws, or it draws nothing."""
        if self.code is None:
            raise ValueError("a shape series states the `code` it reads")
        return self


__all__ = [
    "Blend",
    "Clip",
    "ClipBy",
    "ClipRow",
    "Filter",
    "FilterKind",
    "Point",
    "SeriesMark",
    "ShapeGeometry",
    "ShapeSeries",
    "Share",
    "Transform",
    "TransformRow",
]
