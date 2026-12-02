"""Cut an oversized spanning head at its measured text lines, never through a part."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import replace

from .block_layout import height_of
from .blocks import Part
from .errors import FlowError
from .write import _pixel


def head_pages(
    parts: Sequence[Part], first_room: int, page_room: int
) -> Iterator[tuple[list[Part], int]]:
    """Yield measured slices and their heights, keeping each part in its original order.

    A picture or other non-text part stays whole. Overlapping parts share a cut, so this
    does not separate a plate by arbitrarily moving only one of its pictures.
    """
    cursor = 0
    end = height_of(parts)
    plate = [part for part in parts if part.group_id == "exhibit:story"]
    plate_top = min((part.y_px for part in plate), default=0)
    plate_bottom = max((part.y_px + part.height_px for part in plate), default=0)
    room = first_room
    while cursor < end:
        cut = min(cursor + room, end)
        while True:
            previous = cut
            if plate_top < cut < plate_bottom:
                cut = plate_top
            for part in parts:
                top, bottom = part.y_px, part.y_px + part.height_px
                if not top < cut < bottom:
                    continue
                if part.type == "text" and part.lines and part.line_px:
                    # The line height is a type measurement (it may be a half); the cut is a
                    # page coordinate, so it lands on a whole pixel (write's own rule).
                    lines = (cut - top) // part.line_px
                    cut = min(cut, _pixel(top + lines * part.line_px))
                else:
                    cut = min(cut, top)
            if cut == previous:
                break
        if cut <= cursor:
            raise FlowError("an oversized lead head contains a part that cannot fit a page")
        sliced: list[Part] = []
        for part in parts:
            top, bottom = part.y_px, part.y_px + part.height_px
            if bottom <= cursor or top >= cut:
                continue
            start = max(top, cursor)
            stop = min(bottom, cut)
            if part.type == "text" and part.lines and part.line_px:
                first = int((start - top) // part.line_px)
                last = int((stop - top) // part.line_px)
                sliced.append(
                    replace(
                        part,
                        y_px=_pixel(start - cursor),
                        height_px=_pixel(stop - start),
                        lines=part.lines[first:last],
                        finding=part.finding if first == 0 else None,
                        glyphs=part.glyphs if first == 0 else (),
                    )
                )
            else:
                sliced.append(replace(part, y_px=_pixel(top - cursor)))
        yield sliced, cut - cursor
        cursor = cut
        room = page_room
