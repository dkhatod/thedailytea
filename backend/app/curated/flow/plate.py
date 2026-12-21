"""The plate gate: how a head's picture may take the room its page leaves (§7.5 step 2).

A page's head picture grows into the slack under it, bounded by the page's own edge: a
picture 400 px wide in a 342 px phone column printed past the paper (the manager's review,
round 12). This module holds that gate; `pour` calls it before and after the pour of a
section, so the rule lives in one place.

ADR-0113 §3 adds the bleed: a picture whose treatment row earns `bleed` opens across the
page's trim, not the content measure. `bleed_box` states that box; the lead's own opener
asks this module for it, and no other drawing changes.
"""

from __future__ import annotations

from typing import Protocol

from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame

from .block_parts import Part
from .measure.fits import FitCode, Growable, grow


def grow_room(frame: Frame, picture: Part) -> int:
    """How wide a head's picture may grow: to the content's right edge, never past it.

    `flow.js` grows a notice's picture into the row and lets the words narrow; our pour does
    not reflow a row, so the growth is bounded by the page's own edge here. Reflowing the row
    is the next step, and it needs the block re-rendered.
    """
    return frame.content_px - picture.x_px


def record(frame: Frame, head: tuple[Part, ...], start: int, top_px: int) -> Growable | None:
    """The growable the head's picture earns, or None when it cannot grow or has no room."""
    for index, part in enumerate(head):
        if part.type != "picture" or not part.grow_to_px or not part.height_px:
            continue
        room = grow_room(frame, part)
        if room <= part.w_px:
            continue
        return Growable(
            picture=start + index,
            head_from=start,
            head_to=start + len(head),
            top_px=top_px + part.y_px,
            width_px=part.w_px,
            height_px=part.height_px,
            grow_to_px=min(part.grow_to_px, room),
        )
    return None


class PouredPage(Protocol):
    """The page a pour is filling, as much of it as `grow_head` touches.

    Declared here rather than imported from the pour: this module keeps the arithmetic and
    the pour keeps its state, so the two share a shape and not a class.
    """

    y: int
    primitives: list[Primitive]
    fit: list[FitCode]
    grow: Growable | None


def grow_head[PageStateT: PouredPage](
    page_state: PageStateT, frame: Frame, bottom_px: int, line_px: int
) -> tuple[PageStateT, int, FitCode | None]:
    """The page with its head picture grown, the room that moved, and the fit it records.

    `page_state` is the pour's own `_PageState`: this function touches `primitives`, `y` and
    `fit` only, so the pour keeps its state and this module keeps the arithmetic.
    """
    growable = page_state.grow
    if growable is None:
        return page_state, 0, None
    primitives, moved, record = grow(
        page_state.primitives,
        growable,
        bottom_px=bottom_px,
        line_px=line_px,
    )
    page_state.primitives = primitives
    page_state.y += moved
    if record is not None:
        page_state.fit.append(record)
    return page_state, moved, record


__all__ = ["grow_head", "grow_room", "record"]
