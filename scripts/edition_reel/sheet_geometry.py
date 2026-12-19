"""Where the shooter puts each page on its contact sheet, in native pixels.

The sheet is one PNG the browser painted: a grid of page frames inside a padded viewport.
Its geometry has ONE author — this module — because two readers crop it (the art director's
loop and `pages.py`, the door a person knocks on) and a wrong offset shows as a pale strip
down a page's left edge (measured 1 December 2026: every planned x stood 25 px left of the
page, because the viewport's CSS pad is 24 px and the shot's own margin adds 25 more).

Nothing here knows a style, a day or a page: a manifest's `grid`, the sheet's pixel size,
and how many pages it holds.
"""

from __future__ import annotations

from typing import Any


def sheet_pad(
    grid: dict[str, Any], *, sheet: tuple[int, int], pages: int, height_px: int
) -> tuple[int, int]:
    """The shooter's real pad: its manifest value, else measured from the PNG.

    The CSS pad in shoot.mjs is 24 px, but the captured viewport adds 25 px of
    horizontal chrome; the manifest's `pad` is the authority when it states one.
    Measuring both axes from the sheet keeps an older manifest honest too.
    """
    stated = grid.get("pad")
    if isinstance(stated, dict):
        return int(stated["x"]), int(stated["y"])
    if isinstance(stated, (int, float)):
        return int(stated), int(stated)
    columns = max(1, int(grid.get("columns", 1)))
    width = int(grid["width"])
    gap = int(grid.get("gap", 0))
    # The shooter's viewport has a 2560 px floor: its manifest may state more
    # strips than fit at this frame width. The sheet itself is the authority.
    columns = min(columns, max(1, sheet[0] // max(1, width + gap)))

    def fitted(total: int, most: int, size: int) -> tuple[int, float]:
        # A stale manifest can state one more strip than the sheet holds. Pick the
        # strip count whose pad is a plausible viewport margin, never a negative one.
        options = [
            (count, (total - (count * size + (count - 1) * gap)) / 2)
            for count in range(1, most + 1)
        ]
        viable = [(count, pad) for count, pad in options if pad >= 0]
        if not viable:
            raise ValueError(f"sheet {total} does not fit the grid {grid}")
        plausible = [(count, pad) for count, pad in viable if pad <= 80]
        return (plausible or viable)[-1]

    used_columns, x = fitted(sheet[0], columns, width)
    rows = max(
        1,
        min(
            (pages + used_columns - 1) // used_columns,
            sheet[1] // max(1, height_px + gap),
        ),
    )
    _used_rows, y = fitted(sheet[1], rows, height_px)
    return round(x), round(y)


def page_crop(
    grid: dict[str, Any], height_px: int, index: int, pad: tuple[int, int]
) -> tuple[int, int, int, int]:
    """Where a page sits in the shooter's sheet, in native pixels."""
    columns = max(1, int(grid.get("columns", 1)))
    width = int(grid["width"])
    gap = int(grid.get("gap", 0))
    return (
        pad[0] + (index % columns) * (width + gap),
        pad[1] + (index // columns) * (height_px + gap),
        width,
        height_px,
    )


def page_origins(
    grid: dict[str, Any], *, sheet: tuple[int, int], pages: int, height_px: int
) -> tuple[tuple[int, int], ...]:
    """Every page's top-left corner on the sheet: the pad, then the grid, once each."""
    pad = sheet_pad(grid, sheet=sheet, pages=pages, height_px=height_px)
    return tuple(page_crop(grid, height_px, index, pad)[:2] for index in range(max(0, pages)))


__all__ = ["page_crop", "page_origins", "sheet_pad"]
