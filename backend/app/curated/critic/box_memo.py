"""One page's painted rectangles, memoised by page identity across the critic's rules.

Split out of `critic/geometry.py` (which sat at its recorded budget); the critic asks one
page for its boxes from the rhythm judge, the art law and the badness tally. The page is an
immutable frozen model; the weak reference keeps no page alive and the list is copied out.
"""

from __future__ import annotations

import weakref

from app.curated.contracts.page_boxes import drawn_box
from app.curated.contracts.page_plan import Page

_BOXES: dict[int, tuple[weakref.ReferenceType[Page], tuple[object, ...]]] = {}
_BOXES_MAX = 4096


def boxes_of(page: Page) -> list:
    """One page's primitives, as the rectangles the reader paints into (transform bounds)."""
    from .geometry import Box

    hit = _BOXES.get(id(page))
    if hit is not None and hit[0]() is page:
        return list(hit[1])
    boxes = tuple(Box(*drawn_box(p), p) for p in page.primitives)
    if len(_BOXES) >= _BOXES_MAX:
        _BOXES.clear()
    _BOXES[id(page)] = (weakref.ref(page), boxes)
    return list(boxes)
