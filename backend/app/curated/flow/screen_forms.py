"""The screen's stated-form fallback: the smallest published form that holds its box."""

from __future__ import annotations

import math

from app.curated.contracts.facts import Picture
from app.curated.contracts.picture_facts import of

from .picture_width import stated_at


def stated_form(picture: Picture, box: tuple[int, int], density: float) -> Picture:
    """The picture at the smallest STATED form whose own content holds the box, else its largest.

    Only the forms the facts state (`PictureFacts.renditions`, derived from the source's own
    published ladder) are candidates, so the address a page prints is always one of the item's.
    A picture that states no form keeps the address it has.
    """
    renditions = sorted(of(picture).renditions, key=lambda one: one.w_px * one.h_px)
    if not renditions:
        return picture
    want = (math.ceil(box[0] * density), math.ceil(box[1] * density))
    held = next(
        (
            one
            for one in renditions
            if one.content_px[0] >= want[0] and one.content_px[1] >= want[1]
        ),
        None,
    )
    return stated_at(picture, held or renditions[-1])


__all__ = ["stated_form"]
