"""Cut an oversized spanning head at its measured text lines, never through a part."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import replace

from .block_parts import Part
from .measure.block_layout import height_of
from .page_primitives import _pixel
from .placement_errors import FlowError


def head_pages(
    parts: Sequence[Part], first_room: int, page_room: int
) -> Iterator[tuple[list[Part], int]]:
    """Yield measured slices and their heights, keeping each part in its original order.

    A picture or other non-text part stays whole. Overlapping parts share a cut, so this
    does not separate a plate by arbitrarily moving only one of its pictures.

    **A row is not cut either.** Parts that share a `group_id` are one item (a rundown row's
    title, picture, words and credit). When the item fits a page, a cut never falls inside it:
    the whole row moves to the next page, so a credit line is never left alone as a page.
    """
    cursor = 0
    end = height_of(parts)
    plate = [part for part in parts if part.group_id == "exhibit:story"]
    plate_top = min((part.y_px for part in plate), default=0)
    plate_bottom = max((part.y_px + part.height_px for part in plate), default=0)
    spans = _item_spans(parts, page_room)
    room = first_room
    while cursor < end:
        cut = min(cursor + room, end)
        while True:
            previous = cut
            if plate_top < cut < plate_bottom:
                cut = plate_top
            for top, bottom in spans:
                if top < cut < bottom and top > cursor:
                    cut = top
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


def _item_spans(parts: Sequence[Part], page_room: int) -> list[tuple[int, int]]:
    """The vertical span of each item (parts sharing a group) that is whole enough to keep whole."""
    boxes: dict[str, tuple[int, int, int]] = {}
    for part in parts:
        if not part.group_id or part.group_id == "exhibit:story":
            continue
        top, bottom, count = boxes.get(part.group_id, (part.y_px, 0, 0))
        boxes[part.group_id] = (
            min(top, part.y_px),
            max(bottom, part.y_px + part.height_px),
            count + 1,
        )
    return [
        (top, bottom)
        for top, bottom, count in boxes.values()
        if count > 1 and bottom - top <= page_room
    ]
