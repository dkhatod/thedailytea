"""The closing plate: the whole paper laid out as a press sheet, one tile per page.

A printer lays a signature's pages out on one sheet before the plate is made. When the
record's last page has room left, the colophon prints that sheet: every page of the paper
as a page-shaped tile in the ink the page printed. It reads the same list as the colour bar
at the head (`ColophonInk`), so it is that list's second consumer, and it asks the page for
room: the tiles grow to the largest size the room allows (`beat.closing_plate_share`), and
a page with too little room (`beat.closing_plate_min_share`) prints none.
"""

from __future__ import annotations

from collections.abc import Sequence
from urllib.parse import quote

from app.curated.contracts.beat import BeatStyle
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame

from ..colophon_facts import ColophonInk

#: The space between tiles, as a share of a tile's width: a gutter, not a frame.
TILE_GUTTER = 0.14
#: The narrowest tile that still reads as a page.
MIN_TILE_PX = 10


def sheet_rows(
    count: int, content_px: int, aspect: float, room_px: int
) -> tuple[int, int, int, int] | None:
    """The `(rows, columns, tile_w, tile_h)` that fills the room best, or None if none fits.

    The largest tile wins: it is as wide as the measure allows and as tall as `room_px` allows,
    so a short paper prints fewer, larger pages in a narrower sheet, never a refusal.
    """
    best: tuple[int, int, int, int] | None = None
    for rows in range(1, count + 1):
        columns = -(-count // rows)
        wide = content_px / (columns + (columns - 1) * TILE_GUTTER)
        tall = room_px / (rows + (rows - 1) * TILE_GUTTER) / aspect
        tile_w = int(min(wide, tall))
        tile_h = int(tile_w * aspect)
        gutter = int(tile_w * TILE_GUTTER)
        if tile_w < MIN_TILE_PX or rows * tile_h + (rows - 1) * gutter > room_px:
            continue
        if best is None or tile_w > best[2]:
            best = (rows, columns, tile_w, tile_h)
    return best


def imposition(
    frame: Frame,
    inks: Sequence[ColophonInk],
    beat: BeatStyle,
    *,
    room_px: int,
    free_px: int | None = None,
) -> Primitive | None:
    """The sheet as one picture at the content measure, or None when the page has no room.

    `beat.closing_plate_min_share` is the share of the content height the last page keeps
    **free** (`free_px`, the page's own slack), so the gate reads that room before the caption
    and foot air are subtracted; `room_px` is the room left for the sheet itself after them,
    and `beat.closing_plate_share` sizes the tiles inside it.
    """
    content_h = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    free = room_px if free_px is None else free_px
    if not inks or free < content_h * beat.closing_plate_min_share or room_px <= 0:
        return None
    ceiling = min(int(room_px * beat.closing_plate_share), frame.content_px)
    laid = sheet_rows(len(inks), frame.content_px, frame.height_px / frame.width_px, ceiling)
    if laid is None:
        return None
    rows, columns, tile_w, tile_h = laid
    gutter = int(tile_w * TILE_GUTTER)
    # The sheet is justified: the columns share the measure, so its edges are the page's own.
    across = (frame.content_px - columns * tile_w) / (columns - 1) if columns > 1 else 0
    width = frame.content_px if columns > 1 else tile_w
    height = rows * tile_h + (rows - 1) * gutter
    tiles = "".join(
        _tile(
            round(i % columns * (tile_w + across)),
            i // columns * (tile_h + gutter),
            tile_w,
            tile_h,
            one.ink,
        )
        for i, one in enumerate(inks)
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">{tiles}</svg>'
    )
    return Primitive(
        type="picture",
        x_px=frame.margin_left_px,
        y_px=0,
        w_px=width,
        h_px=height,
        role="ground",
        src="data:image/svg+xml;charset=utf-8," + quote(svg, safe=""),
        alt="Every page of this edition as a tile in the ink the page printed",
    )


def _tile(x: int, y: int, w: int, h: int, ink: str) -> str:
    """One page: its ink, a head bar and a text block in paper, so a tile reads as a page."""
    inset = round(w * 0.14)
    paper = 'fill="#fff" fill-opacity="{}"'
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{ink or "none"}"/>'
        f'<rect x="{x + inset}" y="{y + round(h * 0.09)}" width="{round(w * 0.5)}" '
        f'height="{max(round(h * 0.05), 1)}" {paper.format(0.55)}/>'
        f'<rect x="{x + inset}" y="{y + round(h * 0.26)}" width="{w - 2 * inset}" '
        f'height="{round(h * 0.62)}" {paper.format(0.2)}/>'
    )
