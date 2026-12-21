"""The marks one form leaves on a plan primitive (ADR-0088 amendment 15 §2).

A mark is not a primitive type: it is an optional field on an existing `Primitive`,
stamped once by `flow.compile_form_marks` from an `ArtDirection.forms` record. The reader
drawn after this contract needs no form id and makes no art decision.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from .block_language import EffectCode
from .common import CODE, CuratedModel, HexColour, Reason
from .form_grammar import FillFallback, Plane
from .form_route import FactPath, FormId
from .picture_scale import PictureTreatment

#: A picture's focal point as two 0..1 shares; a crop that cuts it fails geometry.
Share = Annotated[float, Field(ge=0, le=1)]


class FormMarks(CuratedModel):
    """One primitive's share of the form: a layer, a fill, a scale, a colour, a word."""

    route_id: str = Field(min_length=1, pattern=CODE)
    form: FormId = Field(min_length=1, pattern=CODE)
    plane: Plane | None = None
    cross: bool = False
    fill_src: FactPath | None = None
    #: The picture's stated focal share, so a filled glyph crops it without a seam.
    fill_focal: tuple[Share, Share] | None = None
    fill_colour: HexColour | None = None
    fill_fallback: FillFallback | None = None
    #: The ink a refused numeral fill prints in: one of the show's own measured colours
    #: that clears the plane's floor, or the page's paper. The reader draws this hex.
    fill_ink: HexColour | None = None
    fill_treatment: PictureTreatment | None = None
    #: Why this art fills the numeral, and — when it may not — why the fill was
    #: refused: one structured sentence for either decision, never prose.
    fill_reason: Reason | None = None
    focal: tuple[Share, Share] | None = None
    monumental: bool = False
    scale_role: Literal["display", "small"] | None = None
    tint: HexColour | None = None
    #: The palette's own night, accent and ink: a ground's colour, not a style constant.
    night: HexColour | None = None
    accent: HexColour | None = None
    ink: HexColour | None = None
    #: A plane dissolves into the ground over this many pixels; a scrim covers only the
    #: text's side of a band, over this many pixels. Both are style values.
    feather_px: int = Field(default=0, ge=0, le=120)
    scrim_px: int = Field(default=0, ge=0)
    #: The solid part of the scrim, before it fades: the type's own column (docs §13).
    scrim_core_px: int = Field(default=0, ge=0)
    scrim_side: Literal["left", "right", "bottom", "top"] = "left"
    kicker: str | None = None
    #: The closed effect codes this primitive was compiled from, for the judge's reader.
    effects: tuple[EffectCode, ...] = ()
    art_area_pct: float | None = Field(default=None, ge=0, le=1)
    bleed: bool = False
    rhythm: tuple[str, ...] = ()


__all__ = ["FormMarks", "Share"]
