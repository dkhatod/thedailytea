"""The cover's air: how a page's spare height is spent, named, and never a hole (§12.4).

A cover is a whole page, so its spare height is a design decision, not leftover: a picture
cover may breathe between its blocks, a type cover breathes once and glues its block, a rundown
breathes around its street of rows, a quiet cover spends its spare in at most two stated fields,
and a short page says so. The three closing furniture lines are stacked here too, because three
separately rendered lines once printed on top of each other: a tail's gaps are stated, never left
to y=0.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.style import Frame, Style

from ..block_parts import Part
from ..measure.block_layout import height_of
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
    return pin_foot(parts, room)


def gaps_below_head(parts: list[Part], head: list[Part]) -> int:
    """How many gaps stand between the masthead's last band and the page's closing furniture.

    A band is every part that shares a y. This is the number of places a type front holds its
    blocks apart, which the page reserves before it asks the lead for words.
    """
    bands = sorted({part.y_px for part in parts})
    return max(0, len(bands) - len({part.y_px for part in head}) - 1)


def one_band(
    parts: list[Part], head: list[Part], room: int, glue_px: int
) -> tuple[list[Part], int]:
    """A type front breathes once: one band after the masthead, then its blocks glued.

    A picture cover's parts may each take a breath (`spread`), and a type front took the same
    spread: page one of `2026-12-01` left eleven bands of 51 to 73 px between the masthead, the
    date line, the kicker, the headline, the credit and the rows, so the front read as floating
    lines rather than one composed breath (the manager's read, and the rundown cover's own rule).
    A printed type front breathes in one place - between the masthead and the lead - and holds
    every block under it at one stated step, `glue_px`.

    `glue_px` is not optional: `stack` puts one block directly under the next, so a page that is
    not spread has no gap at all between its blocks, and "Also today" then opens on the last line
    of the standfirst (measured on the first draft of this rule, 14 December). What the front could
    not spend on the story is the band, in one place, where a reader reads it as a front page
    rather than as a hole.
    """
    bands = sorted({part.y_px for part in parts})
    head_bands = len({part.y_px for part in head})
    if len(bands) <= head_bands:
        return parts, 0
    index_of = {y: index for index, y in enumerate(bands)}
    # The gap each band stands below the masthead: -1 for the head's own, 0 for the first one under
    # it, 1.. for every band after that. The 0 gap becomes the band; the 1.. gaps take `glue_px`.
    below = {y: index_of[y] - head_bands for y in bands}
    gaps = len(bands) - head_bands - 1
    step = min(glue_px, max(0, room - height_of(parts)) // max(1, gaps))
    shifts = {y: step * max(0, below[y]) for y in bands}
    glued = [replace(part, y_px=part.y_px + shifts[part.y_px]) for part in parts]
    band = max(0, room - height_of(glued))
    final = {y: shifts[y] + (band if below[y] >= 0 else 0) for y in bands}
    return pin_foot(
        [replace(part, y_px=part.y_px + final[part.y_px]) for part in parts], room
    ), band


def pin_foot(parts: list[Part], room: int) -> list[Part]:
    """The closing block stands on the foot, so the page has no hole under its last line."""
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


def band_px(style: Style) -> int:
    """The band a type front reserves before it asks the lead for its words.

    The style's own deepest spacing step: `space.scale_px` doubles (6, 12, 24, 48), and the critic
    reads a hole deeper than 48 px as dead air (`critic.fill.CELL_HOLE_PX`, `FOOT_HOLE_PX` above).
    Reserving it means the front spends its room on the story and still breathes once, instead of
    choosing between a full page and a clear one.
    """
    return max(style.tokens.spacing_px)


def glue_px(style: Style) -> int:
    """The step a type front holds between two of its blocks: the style's own stated spacing.

    The first step at or above 24 px, the idiom `tail_gap` uses for the closing furniture: a
    detail page's blocks stand further apart than a block's own lines (9 to 18 px) and closer
    than the one band the front keeps for its breath.
    """
    spacing = style.tokens.spacing_px
    return next((one for one in spacing if one >= 24), spacing[-1])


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
