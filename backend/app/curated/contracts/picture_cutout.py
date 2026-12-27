"""The cut-out a producer offers: where the plate is, what made it, how big it holds.

Its own module because `picture_facts.py` sits at its ceiling and this is one responsibility: the
offer's shape, its two closed vocabularies, and the reason a picture offers none. `picture_facts.py`
imports it and re-exports it, so every caller that reads `PictureFacts.cutout` and every test that
imports `PictureCutout` from the fact family keeps working: a move, not a rewrite.

One offer, not two competing ones (owner, D214): `url` is the derived store's served reference,
`model` names the matting model that cut it or the supplied asset that pins its alpha, `kind`
what the cut is *for* (`portrait`, `object`, `general`), and `holds_px` the widest size the cut
edge prints clean at — the matte's own measured fact (MK1). A cut-out never prints above its hold:
the composer refuses with `clip.mask_too_small {holds_px, need_px}`, and the page falls back to
the uncut picture. Additive and optional, so no `SCHEMA_VERSION` bump (ADR-0094 amendment 01's
rule).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from .common import CuratedModel
from .picture_cutout_words import CutoutAbsent as CutoutAbsent

SHA256_PATTERN = r"^[0-9a-f]{64}$"


class PictureCutoutAsset(CuratedModel):
    """The pack asset a supplied alpha ships as: its path, pinned digest and licence."""

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=SHA256_PATTERN)
    licence: str = Field(min_length=1)

    @field_validator("path")
    @classmethod
    def _inside_the_pack(cls, value: str) -> str:
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"asset path {value!r} leaves the pack folder")
        return value


def supplied_model(asset: PictureCutoutAsset) -> str:
    """The model identity a supplied plate is keyed by: its asset path and pinned digest."""
    return f"supplied:{asset.path}@{asset.sha256}"


class PictureCutout(CuratedModel):
    """A picture's alpha cut-out: the offer ADR-0122's break-out prints.

    One offer, not two competing ones (owner, D214): `url` is the derived store's served
    reference (`/cutouts/<digest>.webp`), `model` names the matting model that cut it or the
    supplied asset that pinned its alpha, `kind` what the cut is for (`portrait`, `object`,
    `general`), and `holds_px` the widest size the cut edge prints clean at — the matte's own
    measured fact (MK1). A cut-out never prints above its hold: the composer refuses with
    `clip.mask_too_small {holds_px, need_px}`. `origin` is additive and defaults to `computed`;
    a `supplied` offer pins the pack asset, its licence and the source picture's own digest, and
    stays aligned to that source's frame. Additive and optional, so no `SCHEMA_VERSION` bump
    (ADR-0094 amendment 01's rule).
    """

    url: str = Field(min_length=1, description="The derived store's served reference.")
    model: str = Field(
        min_length=1, description="The matting model, or the supplied asset identity that cut it."
    )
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
    origin: Literal["computed", "supplied"] = Field(
        default="computed",
        description="Whether a matting model computed the alpha or an authorised pack supplied it.",
    )
    asset: PictureCutoutAsset | None = Field(
        default=None,
        description="The supplied alpha's pack asset pin; absent on a computed cut-out.",
    )
    source_digest: str | None = Field(
        default=None,
        pattern=SHA256_PATTERN,
        description="The source picture's sha256 digest a supplied alpha was aligned to.",
    )
    alignment: Literal["same_frame"] = Field(
        default="same_frame",
        description="How the supplied alpha aligns with the source picture: the same frame.",
    )

    @model_validator(mode="after")
    def _origin_states_its_provenance(self) -> Self:
        """One rule: a computed cut-out names no asset, and a supplied one pins its asset."""
        if self.holds_px is not None and self.holds_px > self.px_w:
            raise ValueError("a cut-out never holds wider than its own pixels")
        if self.origin == "computed":
            if self.asset is not None or self.source_digest is not None:
                raise ValueError("a computed cut-out states no supplied asset or source digest")
            return self
        if self.asset is None or self.source_digest is None:
            raise ValueError("a supplied cut-out states its asset and source digest")
        if self.model != supplied_model(self.asset):
            raise ValueError("a supplied cut-out's model names its asset identity")
        if self.alignment != "same_frame":
            raise ValueError("a supplied cut-out is aligned to the source frame")
        return self


__all__ = ["CutoutAbsent", "PictureCutout", "PictureCutoutAsset", "supplied_model"]
