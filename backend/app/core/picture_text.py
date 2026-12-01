"""Burned-in lettering: the boxes a crop must keep clear, measured without reading words.

A drawn title, a logo and a caption strip are the same visual fact: high-contrast strokes in a band.
A line of text is a run of rows whose edge response stands above the frame's own median, and the
words are runs of columns inside it. A busy photograph has grain and foliage, not rows that stand
above the median in a band, and the ink test keeps a texture from reading as strokes.

Nothing here reads the letters. A box is a place a crop must clear, never a claim about the words.
The measure's precision and recall on the labelled set are in `docs/picture-facts.md` §7: it finds a
caption strip and a departures board and misses a title drawn on busy art.
"""

from __future__ import annotations

from typing import Any

#: The width the search runs on: small enough to be cheap, wide enough for a caption's strokes.
TEXT_PX = 480
#: The share of a row or a column that must be stroke before it looks like lettering.
TEXT_EDGE_FLOOR = 0.05
#: How far a text line's edge profile stands above the frame's own median.
TEXT_ROW_RATIO = 1.6
#: The shortest run of rows that can hold a line, and the shortest run of columns a word.
TEXT_BAND_MIN = 3
TEXT_COL_MIN = 4
#: Words on one line are merged when the gap between them is under this many band heights.
TEXT_COL_GAP = 1.4
#: The share of near-extreme tones a box must hold: lettering is ink, a texture is not.
TEXT_INK = 0.10
#: The boxes one frame may state, and the smallest box that can be a word, as a frame share.
TEXT_MAX_BOXES = 8
TEXT_BOX_MIN = 0.01


def runs(flags: Any) -> list[tuple[int, int]]:
    """The half-open runs of True in a boolean sequence, as `(start, stop)`."""
    result: list[tuple[int, int]] = []
    start: int | None = None
    for index, flag in enumerate(flags):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            result.append((start, index))
            start = None
    if start is not None:
        result.append((start, len(flags)))
    return result


def text_boxes(
    image: object,
    *,
    edge: int,
    ink_floor: int,
    ink_ceiling: int,
) -> tuple[tuple[float, float, float, float], ...]:
    """The boxes that carry burned-in lettering, top to bottom, as shares of the frame."""
    import numpy as np
    from PIL import Image, ImageFilter

    grey = image.convert("L")  # type: ignore[attr-defined]
    long_side = max(grey.size)
    if long_side > TEXT_PX:
        ratio = TEXT_PX / long_side
        grey = grey.resize(
            (max(1, round(grey.width * ratio)), max(1, round(grey.height * ratio))),
            Image.Resampling.BILINEAR,
        )
    edges = np.asarray(grey.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    tones = np.asarray(grey, dtype=np.float32)
    if edges.size == 0:
        return ()
    stroke = edges > edge
    height, width = edges.shape
    rows = stroke.mean(axis=1)
    row_floor = max(TEXT_EDGE_FLOOR, float(np.median(rows)) * TEXT_ROW_RATIO)
    boxes: list[tuple[float, float, float, float]] = []
    for y0, y1 in runs(rows >= row_floor):
        band = y1 - y0
        if band < TEXT_BAND_MIN:
            continue
        columns = stroke[y0:y1].mean(axis=0)
        found = [
            (x0, x1) for x0, x1 in runs(columns > TEXT_EDGE_FLOOR * 0.6) if x1 - x0 >= TEXT_COL_MIN
        ]
        if not found:
            continue
        merged = [list(found[0])]
        for x0, x1 in found[1:]:
            if x0 - merged[-1][1] <= band * TEXT_COL_GAP:
                merged[-1][1] = x1
            else:
                merged.append([x0, x1])
        for x0, x1 in merged:
            if (x1 - x0) * band / (width * height) < TEXT_BOX_MIN:
                continue
            area = tones[y0:y1, x0:x1]
            ink = float(((area < ink_floor) | (area > ink_ceiling)).mean())
            if ink < TEXT_INK:
                continue
            boxes.append(
                (
                    round(x0 / width, 3),
                    round(y0 / height, 3),
                    round(x1 / width, 3),
                    round(y1 / height, 3),
                )
            )
            if len(boxes) >= TEXT_MAX_BOXES:
                return tuple(boxes)
    return tuple(boxes)
