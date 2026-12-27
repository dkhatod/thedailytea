"""The picture-scale arithmetic: drawn ÷ native by fit mode, the width ceiling, the limit."""

from __future__ import annotations

from collections.abc import Mapping

from .picture_scale import (
    PictureFit,
    PictureRole,
    PictureScale,
    PictureTolerance,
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


__all__ = ["allowed_limit", "fit_width", "scale_of"]
