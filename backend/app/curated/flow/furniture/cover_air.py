"""The cover's air: how a page's spare height is spent, named, and never a hole (§12.4).

A cover is a whole page, so its spare height is a design decision, not leftover: a picture
cover may breathe between its blocks, a rundown breathes around its street of rows, a quiet
cover spends its spare in at most two stated fields, and a short page says so. The three
closing furniture lines are stacked here too, because three separately rendered lines once
printed on top of each other: a tail's gaps are stated, never left to y=0.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.style import Frame, Style

from ..block_layout import height_of
from ..blocks import Part
from .head import PageBox

#: The deepest band of air a cover may leave between two printed bands, in px.
#: The critic reads a cell hole deeper than 48 px as dead air (`critic.fill.CELL_HOLE_PX`);
#: a cover's own foot is not a cell, so the number is stated here as well, and the composed
#: cover is held to it (`test_a_composed_cover_leaves_no_hole_at_its_foot`).
FOOT_HOLE_PX = 48


def to_the_foot(parts: list[Part], room: int) -> list[Part]:
    """The end block on the foot: the row that closes the page is the lowest thing it prints.

    A cover whose last row stops mid-page leaves a band of white under it (the audit's 150 to
    350 px voids). Spreading the stack already shares the spare height; this pins the closing
    block to the foot as well, so what is left over reads as air between the rows rather than
    a hole under the page's last line.
    """
    spread(parts, room)
    if len(parts) < 2:
        return parts
    tail = parts[-1]
    # The tail's own height, not `height_of([tail])`: the old form read the block's position
    # as if it were its height, so the foot it computed sat `tail.y` short of the room and a
    # full page's tail never pinned (the folio's step could not stand it off, DK's r9 pass).
    foot = room - tail.height_px
    # A page whose words alone are taller than its box records that limit and keeps its own
    # order: pinning the last block to a foot it already passed would print past the box.
    if foot <= tail.y_px or height_of(parts) > room:
        return parts
    above = max((part.y_px + part.height_px for part in parts[:-1]), default=0)
    return [*parts[:-1], replace(tail, y_px=max(above, foot))]


def above_folio(box: PageBox, style: Style) -> PageBox:
    """The cover's working box: one stated gap above the folio band that ends `box`.

    The closing lines are furniture, and the stack's own gap rule holds to the page's
    furniture too: the quiet phone cover's pointer once ended 3 px above the folio (Luna,
    r9), because the tail pinned to a foot the folio's band begins at. The cover composes
    into the room above that one gap, so every path - the fitter's cuts, the quiet cover's
    two fields, the pinned tail and the rundown's street - keeps the step on both frames.
    """
    return PageBox(box.top_px, box.bottom_px - tail_gap(style))


def tail_gap(style: Style) -> int:
    """The gap between the cover's closing furniture lines: the style's own spacing step."""
    spacing = style.tokens.spacing_px
    return next((one for one in spacing if one >= 12), spacing[-1])


def stack_tail(blocks: list[list[Part]], gap_px: int) -> list[Part]:
    """The tail's blocks stacked, with a stated gap between them, never sharing pixels.

    The closing lines are rendered separately, so each starts at y=0; concatenating their
    parts (as this did once) printed the desk label, the contents pointer and the extent on
    top of each other. `stack` would place them flush; a print editor puts one stated gap
    between each (`tail_gap`).
    """
    out: list[Part] = []
    y = 0
    for block in blocks:
        if not block:
            continue
        out.extend(replace(part, y_px=part.y_px + y) for part in block)
        y += height_of(block) + gap_px
    return out


def quiet_air(
    parts: list[Part], head_count: int, tail_count: int, room: int, frame: Frame
) -> tuple[list[Part], int]:
    """Frame the lone lead with two stated fields: half the spare above it, half below.

    A quiet cover prints the lead alone, so its air is the composition (§12.4: breathing
    room in fixed amounts). The spare is split exactly in two, one field between the head
    and the lead and one between the lead and the closing furniture. No field is deeper
    than half the page, which is the budget the cover test asserts; the two fields are
    measured, not left over. A page taller than its box returns the overflow instead.
    """
    spare = room - height_of(parts)
    if spare <= 0 or not parts:
        return parts, max(0, spare)
    above = spare // 2
    below = spare - above
    out = [
        replace(part, y_px=part.y_px + (above if index >= head_count else 0))
        for index, part in enumerate(parts)
    ]
    if tail_count:
        start = len(out) - tail_count
        out[start:] = [replace(part, y_px=part.y_px + below) for part in out[start:]]
    return out, 0


def spread(parts: list[Part], available_px: int) -> None:
    """Give the cover its spare height, evenly between its bands' gaps (page kit §8).

    A band is every part that shares a y: a row's left and right children are one thing the
    reader reads across, so they move together. Spreading by part index (as this did) dropped
    a row's right child `extra` px below its left - the 7 px masthead sag on the live a4 cover
    and the 1 px one on the phone (r11 review, live p01). And dividing the spare by the parts
    instead of the gaps spent ~1 px per band, so a 200 px spare left a 200 px hole at the
    foot (the judge's 28 Nov cover). The spare is shared by the gaps and the remainder is
    given one pixel each from the top, so the last band ends on the foot.
    """
    spare = available_px - height_of(parts)
    if spare <= 0 or len(parts) < 2:
        return
    bands = sorted({part.y_px for part in parts})
    if len(bands) < 2:
        return
    gaps = len(bands) - 1
    extra = spare // gaps
    rest = spare - extra * gaps
    index_of = {y: index for index, y in enumerate(bands)}
    for index, part in enumerate(parts):
        band = index_of[part.y_px]
        parts[index] = replace(part, y_px=part.y_px + extra * band + min(rest, band))


def breathe(parts: list[Part], after: int, available_px: int) -> None:
    """Give a rundown cover its spare height as air around the block, never between rows.

    `spread` is right for a picture cover, whose parts may each take a breath. A rundown's
    rows are one block of type glued at the style's spacing, and DK0392 measured the
    committed cover at 53/53/66 px between rows the style glues at 6: the street read as
    floating lines. So the spare goes half above the block's first row and half at the foot,
    the way a printed cover breathes, and every row moves by the same amount.
    """
    spare = available_px - height_of(parts)
    if spare <= 0 or len(parts) <= after:
        return
    above = spare // 2
    for index in range(after, len(parts)):
        parts[index] = replace(parts[index], y_px=parts[index].y_px + above)
