"""The honest scale of a placed picture: role, fit mode, native pixels and basis.

ADR-0094 states what a picture's pixels are; design §15 rule 6 says a plate is never
upscaled; the round-7 study states its scale in CSS pixels by fit mode. This module is
that one vocabulary, shared by the style, the flow that writes a plan and the critic that
reads it. It holds no drawing and no source lookups.

`treatments` is a closed, extensible set. Adding a later treatment means one vocabulary
entry and its renderer; the guard's arithmetic does not change.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CuratedModel, Px, Reason

#: How the picture fills the box it was given. `cover` is the reader's current
#: `object-fit`; `width` and `height` are the round-7 sky's background-size modes; `whole`
#: fits the picture inside the box and letterboxes it on the paper — the outcome
#: `facts.picture_crop` states as `fit="whole"` when no crop of the aspect keeps the
#: picture's words (BRIEF-SC1; ADR-0116's `wide` shot). No renderer draws `whole` yet.
PictureFit = Literal["cover", "width", "height", "whole"]

#: What the picture is for. A detail is read as a photograph; a ground is architecture.
PictureRole = Literal["detail", "ground"]

#: How a picture is shown (ADR-0113 §3). `none` prints it plainly; `plane_art`, `scrim` and
#: `numeral_fill` are the ground treatments the round-3 look earned; the rest are the moves a
#: page may make with a picture: a column beside the type, a plate across the frame, a bleed
#: to the trim, a strip for a panorama, a pair of two the author set together, a loupe on a
#: named detail, a white-sweep product shot multiplied onto the paper, and a duotone in the
#: article's own deep accent. Each has one renderer; adding one is a name here, a style row
#: and its drawing, and no desk learns a section's name.
PictureTreatment = Literal[
    "none",
    "plane_art",
    "scrim",
    "numeral_fill",
    "column",
    "plate",
    "bleed",
    "strip",
    "pair",
    "loupe",
    "on_paper",
    "duotone",
]

#: What the scale was measured in. A device's DPR changes proxy bytes, not this box.
PictureBasis = Literal["css_px", "unstated"]

#: A declared atmosphere layer shares its sharp source's art but is not a sharp appearance.
#: Its renderer lands after the critic's layer-aware verdict; style data keeps free scale off
#: until then. The contract states the input now so both lanes edit it once.
PictureLayer = Literal["sharp", "atmosphere"]


class PictureScale(CuratedModel):
    """One placed picture's scale, written on the plan next to its box.

    A picture whose source states no usable pixel pair gets `basis="unstated"`; nobody
    guesses a native size, and no verdict is claimed for it. Every other placed picture
    states the CSS-px factor the renderer will draw.
    """

    native_px: tuple[Px, Px] | None = None
    factor: float | None = Field(default=None, ge=0)
    basis: PictureBasis = "css_px"
    fit: PictureFit = "cover"
    role: PictureRole = "detail"
    treatment: PictureTreatment = "none"
    layer: PictureLayer = "sharp"
    blur_sigma_px: int | None = Field(default=None, ge=0)
    floor_px: tuple[Px, Px] | None = None
    clip: Literal["shape", "mask", "cutout"] | None = None
    """The clip the part's move asked for; the block resolves it against the picture's offers."""
    reasons: tuple[Reason, ...] = ()

    @model_validator(mode="after")
    def _stated_or_unstated(self) -> Self:
        """A factor without pixels, or pixels without a factor, states nothing."""
        stated = self.native_px is not None
        if stated != (self.factor is not None) or stated != (self.basis == "css_px"):
            raise ValueError("a picture's scale states pixels, factor and css_px together")
        return self


class PictureTolerance(CuratedModel):
    """What one role may claim: a maximum factor and the treatments that earn it."""

    max_factor: float = Field(ge=1, le=4)
    treatments: tuple[PictureTreatment, ...] = ()


def stated(
    native: tuple[int | None, int | None],
    drawn: tuple[int, int] | None = None,
    *,
    fit: PictureFit = "cover",
    role: PictureRole = "detail",
    treatment: PictureTreatment = "none",
    layer: PictureLayer = "sharp",
    blur_sigma_px: int | None = None,
    floor_px: tuple[Px, Px] | None = None,
    reasons: tuple[Reason, ...] = (),
) -> PictureScale:
    """One scale fact from a source's stated pixels and, when measured, its drawn box.

    An undrawn template carries a placeholder factor of 1.0 only so the model can state
    pixels and factor together; callers use it for the tolerance, never for a verdict.
    """
    pair = (native[0], native[1]) if native[0] is not None and native[1] is not None else None
    shared = {
        "fit": fit,
        "role": role,
        "treatment": treatment,
        "layer": layer,
        "blur_sigma_px": blur_sigma_px,
        "floor_px": floor_px,
        "reasons": reasons,
    }
    if pair is None:
        return PictureScale(basis="unstated", **shared)
    return PictureScale(
        native_px=pair,
        factor=round(scale_of(drawn, pair, fit), 4) if drawn is not None else 1.0,
        basis="css_px",
        **shared,
    )


def scale_of(drawn: tuple[int, int], native: tuple[int, int], fit: PictureFit = "cover") -> float:
    """Drawn px ÷ native px, by the mode the plan states (round-7's own formula).

    `cover` fills the box from the picture's edges, so the factor is the larger of the two;
    `whole` fits the picture inside the box, so it is the smaller — the box's paper bands are not
    the picture and no pixel is stretched into them.
    """
    width, height = drawn
    native_w, native_h = native
    if fit == "width":
        return width / native_w
    if fit == "height":
        return height / native_h
    if fit == "whole":
        return min(width / native_w, height / native_h)
    return max(width / native_w, height / native_h)


def fit_width(
    width: int,
    shrink: float,
    native: tuple[int, int],
    limit: float,
    fit: PictureFit = "cover",
) -> int:
    """The widest a picture may draw at `shrink` without passing `limit`.

    The same rounding as `flow.block_parts._picture` is used for height, so a box measured
    here cannot become an upscale one step later.
    """
    if width < 1 or shrink <= 0 or limit <= 0:
        return 0
    native_w, native_h = native
    ceiling = native_w if fit == "width" else native_h / shrink
    if fit in ("cover", "whole"):
        # Both need the picture's own pixels to hold the box in both directions; they differ in
        # which edge the picture meets, not in the size it may draw at.
        ceiling = min(native_w, native_h / shrink)
    drawn = min(width, int(limit * ceiling))
    while drawn > 1 and scale_of((drawn, round(drawn * shrink)), native, fit) > limit:
        drawn -= 1
    return max(0, drawn) if scale_of((drawn, round(drawn * shrink)), native, fit) <= limit else 0


def allowed_limit(scale: PictureScale, tolerances: Mapping[PictureRole, PictureTolerance]) -> float:
    """A treated ground gets its style tolerance; every other picture gets 1.0."""
    if scale.role == "ground":
        allowed = tolerances.get("ground")
        if allowed is not None and scale.treatment in allowed.treatments:
            return allowed.max_factor
    return 1.0


__all__ = [
    "PictureBasis",
    "PictureFit",
    "PictureLayer",
    "PictureRole",
    "PictureScale",
    "PictureTolerance",
    "PictureTreatment",
    "allowed_limit",
    "fit_width",
    "scale_of",
    "stated",
]
