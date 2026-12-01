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


def _content_span(profile: list[float]) -> tuple[int, int] | None:
    """The first and last index whose energy carries content, or `None` when one side is a bar.

    A bar is a border whose detail is a small share of the frame's own loudest column: black for a
    letterbox, a blurred copy for a pillarbox. Both answer the same rule, so one measurement covers
    the two shapes a source gives us wrong.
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
    low = first / len(profile)
    high = (len(profile) - 1 - last) / len(profile)
    # A bar is symmetric: the same quiet margin on both sides of one axis. A dark rim or a vignette
    # is not, so no photograph is cropped as if it were letterboxed.
    if low < BAR_MIN_SHARE or high < BAR_MIN_SHARE or abs(low - high) > BAR_BALANCE:
        return None
    return first, last


def _bands(
    picture: object,
) -> tuple[tuple[float, float, float, float] | None, str | None, float | None]:
    """`(frame box, bar kind, caption share)`: where the picture really is, and where its text is.

    A source hands us a file whose shape is not the picture's: YouTube serves a vertical short
    inside a 16:9 frame, its 9:16 content in the middle third and a blurred copy either side; a
    broadcast clip arrives letterboxed. The frame box is the content's own rectangle, normalised, so
    a crop and an aspect can be taken from it. The caption share is the burned-in band at the foot
    of that content: text baked into the pixels, which a page may avoid rather than print under a
    headline.
    """
    from PIL import Image, ImageFilter

    grey = picture.convert("L")  # type: ignore[attr-defined]
    long_side = max(grey.size)
    if long_side > BAND_PX:
        ratio = BAND_PX / long_side
        grey = grey.resize(
            (max(1, round(grey.width * ratio)), max(1, round(grey.height * ratio))),
            Image.Resampling.BILINEAR,
        )
    edges = grey.filter(ImageFilter.FIND_EDGES)
    columns = _profile(edges, "column")
    rows = _profile(edges, "row")
    if not columns or not rows:
        return None, None, None
    span_x = _content_span(columns)
    span_y = _content_span(rows)
    pillar = span_x is not None
    letter = span_y is not None
    width, height = len(columns), len(rows)
    x0, x1 = span_x if span_x is not None else (0, width - 1)
    y0, y1 = span_y if span_y is not None else (0, height - 1)
    # Captions are measured whether or not the file carries bars: burned-in text is a fact about a
    # photograph's foot too, and a page that avoids it needs to know.
    caption = _caption(rows, y0, y1)
    if not pillar and not letter:
        return None, None, caption
    frame = (
        round(x0 / width, 3),
        round(y0 / height, 3),
        round((x1 + 1) / width, 3),
        round((y1 + 1) / height, 3),
    )
    kind = "both" if pillar and letter else "pillar" if pillar else "letter"
    return frame, kind, caption


def _caption(rows: list[float], y0: int, y1: int) -> float | None:
    """The share of the frame's lower half that reads as one band of burned-in text.

    Lettering is a band, not a row: one stroke gives one bright row and a gap, so the profile is
    averaged over `CAPTION_WINDOW` rows before it is judged. A band qualifies when it carries this
    much more edge energy than the frame's own median row and sits in the frame's lower half.
    """
    inside = rows[y0 : y1 + 1]
    if len(inside) < 12:
        return None
    half = CAPTION_WINDOW // 2
    smooth = [
        sum(inside[max(0, index - half) : index + half + 1])
        / len(inside[max(0, index - half) : index + half + 1])
        for index in range(len(inside))
    ]
    ordered = sorted(inside)
    median = ordered[len(ordered) // 2]
    # A flat ground (a synthetic frame, a studio sweep) has a zero median; the absolute floor is
    # then the whole threshold, which is what it is for.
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
        if share >= CAPTION_MIN_SHARE and first >= frame_height * 0.35:
            return round(share, 3)
    return None
