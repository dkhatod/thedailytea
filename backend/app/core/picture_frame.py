"""Where a picture really is inside its file, and where its lettering is.

A source hands us a file whose edges are not the picture's. YouTube serves a vertical Short inside a
16:9 frame, its 9:16 content in the middle third and a blurred copy either side; a broadcast clip
arrives letterboxed. Burned-in captions sit at the foot of the content, so a page that prints the
file whole prints a frame of mush with a subtitle under it.

Three facts come out of one pass, and none of them is a guess:

- **the frame box** -- the content's own rectangle, normalised: a crop and an aspect are taken from
  it, and a Short becomes a portrait picture, which is what it is;
- **which sides carried a bar** -- closed (`pillar` | `letter` | `both`), so the page can state it;
- **the caption share** -- the foot of the frame that reads as one band of text.

A bar is symmetric: the same quiet margin on both sides of one axis. A photograph's dark rim or a
vignette is not, and that is the rule that keeps a vignette from being cut. The frame's own rim is
skipped, because a convolution answers it and it is the loudest column of a pillarboxed file.
"""

from __future__ import annotations

from typing import Any

#: The rim a convolution answers itself: skipped in the search, as the focus measure skips it.
RIM = 2

#: A bar must hold this share of a side before it is called a bar, and must carry this much less
#: detail than the content it frames. A short video is pillarboxed (its 9:16 frame sits inside a
#: 16:9 file, the outer thirds a blurred copy of it), a broadcast clip is letterboxed.
BAR_MIN_SHARE = 0.10
BAR_QUIET_RATIO = 0.35
#: The two margins of one axis differ by no more than this. A pillarbox is symmetric and a letterbox
#: is symmetric; a photograph's dark rim is not, and that is what keeps a vignette from being cut.
BAR_BALANCE = 0.06

#: A bar is also FLAT, not merely quiet: its tones barely vary (a blurred copy) or it is near
#: black (a letterbox). Measured: a vignette over art carries a tone deviation of 25-35 while a
#: blurred pillarbox carries 10.7-17.4 (a lit room blurred keeps a gradient: Veritasium's tape short
#: measured 17.4 on its left bar), so quiet alone would cut a photograph (the 7680x5120 Robotaxi
#: plate stated 'both' before this rule). 20 sits between the two, measured on both.
BAR_FLAT_STD = 20.0
BAR_DARK_MEAN = 24.0

#: Burned-in captions are a band of text: this much more edge energy than the frame's own median
#: row, at least this share of the frame's height, and inside the frame's lower half.
CAPTION_EDGE_RATIO = 1.9
CAPTION_MIN_SHARE = 0.02
CAPTION_FLOOR = 0.06
#: The rows a caption averages over: lettering is a band, and one row of it is a stroke's edge.
CAPTION_WINDOW = 5

#: The long side the bands are measured on. Finer than `ANALYSIS_PX`: a caption band is 3-4 rows of
#: a 256 px copy, too few to tell from a texture, and a bar's edge wants a precise column.
BAND_PX = 512


def _profile(edges: object, axis: str) -> list[float]:
    """The mean edge response along one axis: one number a column (or a row) of the frame."""
    from PIL import Image

    width, height = edges.size  # type: ignore[attr-defined]
    target = (width, 1) if axis == "column" else (1, height)
    strip = edges.resize(target, Image.Resampling.BILINEAR)  # type: ignore[attr-defined]
    return [value / 255.0 for value in strip.tobytes()]


def _flat(tones: Any, axis: str, lo: int, hi: int) -> bool:
    """Whether a margin is flat or near black: the two things a bar is, and a vignette is not."""
    zone = tones[:, lo:hi] if axis == "column" else tones[lo:hi, :]
    if zone.size == 0:
        return False
    return bool(float(zone.std()) <= BAR_FLAT_STD or float(zone.mean()) <= BAR_DARK_MEAN)


def _content_span(profile: list[float], tones: Any, axis: str) -> tuple[int, int] | None:
    """The first and last index whose energy carries content, or `None` when a side is a bar.

    A bar is a border whose detail is a small share of the frame's own loudest column, whose two
    margins match (a pillarbox and a letterbox are symmetric), and which is **flat or near black**.
    The last rule keeps a photograph's vignette from being cut as if it were letterboxed: a quiet
    margin over art still varies, and a bar does not.
    """
    # The frame's own rim answers a convolution too, and it is the loudest column in a pillarboxed
    # file: searching it would call every bar content. The rim the focus measure already skips is
    # skipped here, and its indices are restored on the way out.
    inside = profile[RIM:-RIM] if len(profile) > 2 * RIM else profile
    peak = max(inside) if inside else 0.0
    if peak <= 0.0:
        return None
    loud = [index for index, value in enumerate(inside) if value >= peak * BAR_QUIET_RATIO]
    if not loud:
        return None
    first, last = loud[0] + RIM, loud[-1] + RIM
    length = len(profile)
    low = first / length
    high = (length - 1 - last) / length
    if low < BAR_MIN_SHARE or high < BAR_MIN_SHARE or abs(low - high) > BAR_BALANCE:
        return None
    low_edge = 0
    high_edge = length
    if not _flat(tones, axis, low_edge, first) or not _flat(tones, axis, last + 1, high_edge):
        return None
    return first, last


def _bands(
    picture: object,
) -> tuple[tuple[float, float, float, float] | None, str | None, float | None, float | None]:
    """`(frame box, bar kind, caption share, caption top)`: the picture, and where its text is.

    A source hands us a file whose shape is not the picture's: YouTube serves a vertical short
    inside a 16:9 frame, its 9:16 content in the middle third and a blurred copy either side; a
    broadcast clip arrives letterboxed. The frame box is the content's own rectangle, normalised, so
    a crop and an aspect can be taken from it. The caption share is the burned-in band at the foot
    of that content and its **top edge** is where the band starts: a crop keeps clear of the edge,
    not of a share that rounds a line of text away.
    """
    import numpy as np
    from PIL import Image, ImageFilter

    grey = picture.convert("L")  # type: ignore[attr-defined]
    long_side = max(grey.size)
    if long_side > BAND_PX:
        ratio = BAND_PX / long_side
        grey = grey.resize(
            (max(1, round(grey.width * ratio)), max(1, round(grey.height * ratio))),
            Image.Resampling.BILINEAR,
        )
    tones = np.asarray(grey, dtype=np.float32)
    edges = grey.filter(ImageFilter.FIND_EDGES)
    columns = _profile(edges, "column")
    rows = _profile(edges, "row")
    if not columns or not rows:
        return None, None, None, None
    span_x = _content_span(columns, tones, "column")
    span_y = _content_span(rows, tones, "row")
    pillar = span_x is not None
    letter = span_y is not None
    width, height = len(columns), len(rows)
    x0, x1 = span_x if span_x is not None else (0, width - 1)
    y0, y1 = span_y if span_y is not None else (0, height - 1)
    caption, caption_top = _caption(rows, y0, y1)
    if not pillar and not letter:
        return None, None, caption, caption_top
    frame = (
        round(x0 / width, 3),
        round(y0 / height, 3),
        round((x1 + 1) / width, 3),
        round((y1 + 1) / height, 3),
    )
    kind = "both" if pillar and letter else "pillar" if pillar else "letter"
    return frame, kind, caption, caption_top


def _caption(rows: list[float], y0: int, y1: int) -> tuple[float | None, float | None]:
    """`(share, top)` of the frame's foot that reads as one band of burned-in text.

    Lettering is a band, not a row: one stroke gives one bright row and a gap, so the profile is
    averaged over `CAPTION_WINDOW` rows before it is judged. The band's **top** is the row where it
    starts, as a share of the frame: a crop keeps a margin above it.
    """
    inside = rows[y0 : y1 + 1]
    if len(inside) < 12:
        return None, None
    half = CAPTION_WINDOW // 2
    smooth = [
        sum(inside[max(0, index - half) : index + half + 1])
        / len(inside[max(0, index - half) : index + half + 1])
        for index in range(len(inside))
    ]
    ordered = sorted(inside)
    median = ordered[len(ordered) // 2]
    floor = max(CAPTION_FLOOR, median * CAPTION_EDGE_RATIO)
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for index, value in enumerate(smooth):
        if value >= floor:
            start = index if start is None else start
        elif start is not None:
            runs.append((start, index - 1))
            start = None
    if start is not None:
        runs.append((start, len(smooth) - 1))
    frame_height = len(smooth)
    for first, last in reversed(runs):
        share = (last - first + 1) / frame_height
        if share >= CAPTION_MIN_SHARE and first >= frame_height * 0.62:
            return round(share, 3), round(first / frame_height, 3)
    return None, None
