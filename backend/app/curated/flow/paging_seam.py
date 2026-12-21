"""The page filler's seam: dominance and the last page's end-panel reserve."""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.page_plan import Primitive

from .compose_page import DOMINANT_SHARE, PageFiller
from .crown import CrownedFiller


def carries_a_dominant(parts: Sequence[Primitive], content_px: int, body_px: int) -> bool:
    """Whether a page already carries its spread's dominant: a still across the measure.

    The measure is the content width and the share is `DOMINANT_SHARE` of the body box: a
    picture that wide and that deep is the mass a reader's eye lands on first, wherever the
    page stands it. A page of rows and tiles never answers yes. It reads the *printed*
    primitives, which is what the pour keeps of a page it has closed.
    """
    return any(
        part.role == "picture"
        and part.w_px >= content_px - 1
        and part.h_px >= body_px * DOMINANT_SHARE
        for part in parts
    )


def sheet_carries_a_dominant(pour, body_px: int) -> bool:
    """Whether the sheet this page prints on already carries the spread's dominant.

    A sheet is the page in hand and, while that page is still empty, the page it faces. A
    page that prints on a half-printed page is not the page's dominant: its top band stands
    under the desk's opener or another section's rows.
    """
    content_px = pour.frame.content_px
    sheets = [pour.page.primitives]
    if pour.page.y <= pour.top and pour.pages:
        sheets.append(pour.pages[-1].primitives)
    return any(carries_a_dominant(one, content_px, body_px) for one in sheets)


def _filler_state(filler: PageFiller) -> tuple:
    crowned = list(filler.crowned) if isinstance(filler, CrownedFiller) else None
    companions = list(filler.companions) if isinstance(filler, CrownedFiller) else None
    return (
        list(filler.remaining),
        list(filler.printed),
        filler.page,
        list(filler.still_refused),
        set(filler.drawn),
        dict(filler.fill_lines),
        crowned,
        companions,
    )


def _restore_filler(filler: PageFiller, state: tuple) -> None:
    remaining, printed, page, refused, drawn, fill_lines, crowned, companions = state
    filler.remaining = list(remaining)
    filler.printed = list(printed)
    filler.page = page
    filler.still_refused = list(refused)
    filler.drawn.clear()
    filler.drawn.update(drawn)
    filler.fill_lines.clear()
    filler.fill_lines.update(fill_lines)
    if isinstance(filler, CrownedFiller):
        filler.crowned = list(crowned or [])
        filler.companions = list(companions or [])


def next_page(filler: PageFiller, room_px: int, reserve: int):
    if not reserve:
        return filler.next(room_px)
    state = _filler_state(filler)
    item = filler.next(room_px)
    if item is None or not filler.done:
        return item
    _restore_filler(filler, state)
    reserved = filler.next(room_px - reserve)
    if reserved is not None and filler.done:
        return reserved
    _restore_filler(filler, state)
    return filler.next(room_px)
