"""The rectangle a primitive draws in, after its stated transform."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .page_plan import Primitive


def drawn_box(primitive: Primitive) -> tuple[int, int, int, int]:
    """The box a primitive draws in: its transform's stated bounds, else its own box.

    ADR-0122 item 2: a transformed primitive still states the axis-aligned box it occupies, so
    every invariant and every critic reads the same rectangle the reader paints into. One
    helper, so no caller decides for itself which box a rotation means (ADR-0117).
    """
    if primitive.transform is not None:
        return primitive.transform.bounds_px
    return (primitive.x_px, primitive.y_px, primitive.w_px, primitive.h_px)


__all__ = ["drawn_box"]
