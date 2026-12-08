"""The cut-out a matting model offers: where the plate is, what made it, how big it holds.

Its own module because `picture_facts.py` sits at its ceiling and this is one responsibility: the
offer's shape, its two closed vocabularies, and the reason a picture offers none. `picture_facts.py`
imports it and re-exports it, so every caller that reads `PictureFacts.cutout` and every test that
imports `PictureCutout` from the fact family keeps working: a move, not a rewrite.

One offer, not two competing ones (owner, D214): `url` is the derived store's served reference,
`model` names the matting model that cut it, `kind` what the cut is *for* (`portrait`, `object`,
`general`), and `holds_px` the widest size the cut edge prints clean at — the matte's own measured
fact (MK1). A cut-out never prints above its hold: the composer refuses with
`clip.mask_too_small {holds_px, need_px}`, and the page falls back to the uncut picture.
Additive and optional, so no `SCHEMA_VERSION` bump (ADR-0094 amendment 01's rule).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from .common import CuratedModel

#: Why a picture offers no cut-out, when it offers none. Closed, so a page states the difference.
type CutoutAbsent = Literal[
    "small_size",
    "over_budget",
    "model_absent",
    "no_subject",
    "not_eligible",
]


class PictureCutout(CuratedModel):
    """A matting model's alpha cut-out of this picture: the offer ADR-0122's break-out prints.

    One offer, not two competing ones (owner, D214): `url` is the derived store's served
    reference (`/cutouts/<digest>.webp`), `model` names the matting model that cut it, `kind`
    what the cut is for (`portrait`, `object`, `general`), and `holds_px` the widest size the
    cut edge prints clean at — the matte's own measured fact (MK1). A cut-out never prints above
    its hold: the composer refuses with `clip.mask_too_small {holds_px, need_px}`. Additive and
    optional, so no `SCHEMA_VERSION` bump (ADR-0094 amendment 01's rule).
    """

    url: str = Field(min_length=1, description="The derived store's served reference.")
    model: str = Field(min_length=1, description="The matting model that cut the figure.")
    kind: Literal["portrait", "object", "general"] = "general"
    px_w: int = Field(gt=0, description="The cut-out file's own width.")
    px_h: int = Field(gt=0, description="The cut-out file's own height.")
    holds_px: int | None = Field(
        default=None,
        ge=1,
        description=(
            "The widest print size the cut edge holds, measured from its edge quality. Absent: "
            "the file holds at its own `px_w` (never above 1:1)."
        ),
    )


__all__ = ["CutoutAbsent", "PictureCutout"]
