"""The one picture-shape vocabulary: a band, a `whole` verdict, and the strip ratio.

A picture's shape is a fact about the material, not a frame (DK0471): every layout module
asks this module for it, and none derives its own ratio. `facts.pictures.shape` computes the
`PictureShape` once in the facts layer and stores it on the `Picture` fact; `is_beacon` reads
`band_of` for its strip test, so the beacon and the frame cannot disagree about a strip.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from .common import CuratedModel

#: The one shape vocabulary every layout module asks (DK0471). A picture's width over its
#: height falls in one band; the bands are a fact about the material, not a frame. The
#: thresholds are stated once, here, beside the beacon's strip ratio: portrait < 0.90,
#: square 0.90..1.11, landscape 1.11..2.00, panorama 2.00..8.00, and strip >= 8.00.
#:
#: `BAND_RATIO` is the strip threshold, not a second copy: a picture wider than eight times
#: its height is a section rule or a divider (a 750x10 stripe, a 1503x65 band, a 1150x36
#: rule); no photograph on the six private days reaches 6:1. A band cannot be drawn as a
#: plate, so it is not a picture (DK0402).
SQUARE_MIN = 0.90
SQUARE_MAX = 1.11
PANORAMA_MIN = 2.00
BAND_RATIO = 8


class PictureBand(StrEnum):
    """A picture's band: the one word every reader uses for its shape."""

    PORTRAIT = "portrait"
    SQUARE = "square"
    LANDSCAPE = "landscape"
    PANORAMA = "panorama"
    STRIP = "strip"


def band_of(width: int | None, height: int | None) -> PictureBand | None:
    """A picture's band from its pixel size, or `None` when no size is stated.

    The one classifier: `Picture.shape` reads it, and `is_beacon` reads it instead of
    keeping its own ratio test, so the beacon and the frame cannot disagree about a strip.
    """
    if not width or not height or width <= 0 or height <= 0:
        return None
    ratio = width / height
    if ratio < SQUARE_MIN:
        return PictureBand.PORTRAIT
    if ratio <= SQUARE_MAX:
        return PictureBand.SQUARE
    if ratio < PANORAMA_MIN:
        return PictureBand.LANDSCAPE
    if ratio < BAND_RATIO:
        return PictureBand.PANORAMA
    return PictureBand.STRIP


class PictureShape(CuratedModel):
    """What a picture's own material is: its band, and whether it may be cropped.

    Computed once in the facts layer (`facts.pictures.shape`) and stored on the `Picture`
    fact, additive: no `SCHEMA_VERSION` bump (ADR-0094 amendment 01's rule for optional
    fields). `whole` is lettering, a chart or cover art — art whose meaning is the marks on
    it — and it is never cropped. `unmeasured` says the file states no `ink`/`flat`/`edge`,
    and the flow frames it as whole because a picture we cannot see must not be cropped.
    """

    band: PictureBand | None = None
    whole: bool = False
    card: bool = Field(
        default=False,
        description="Sparse text on a flat colour ground: a still that says nothing new.",
    )
    stated: bool = Field(default=False, description="Whether the pixels state a size.")
    aspect: float | None = Field(
        default=None, gt=0.0, description="The picture's width over its height."
    )
    unmeasured: bool = Field(
        default=False,
        description=(
            "Whether the whole rule's numbers are absent. A layout frames an unmeasured "
            "picture as whole: never crop what the engine cannot see."
        ),
    )
