"""One sampler for type on art: the engine and the falsifier read the same ground.

The rule a page states is measured once — the picture's own quiet cells under the glyph
run, through the reader's centred `cover` crop of the picture's stated frame, composited
with the scrim the plan draws (a solid core, then a fade). The composer measures with
these functions; the dev falsifier imports them, so a box cannot pass one and fail the
other.
"""

from __future__ import annotations

from app.curated.contracts.common import contrast_ratio
from app.curated.contracts.facts import Picture
from app.curated.contracts.picture_facts import of

#: The scrim's strongest alpha, as the reader draws it (`Primitive.svelte`).
SCRIM_ALPHA = 0.94
#: WCAG AA floors: body type clears 4.5:1, display type (>= 24 px) 3:1.
BODY_FLOOR = 4.5
DISPLAY_FLOOR = 3.0
DISPLAY_PX = 24


def scrim_alpha(along: float, scrim_px: int, core_px: int) -> float:
    """The scrim's alpha at a distance along its side: solid over the core, then a fade."""
    if scrim_px <= 0:
        return 0.0
    if along <= core_px:
        return SCRIM_ALPHA
    if along >= scrim_px:
        return 0.0
    return SCRIM_ALPHA * (1.0 - (along - core_px) / (scrim_px - core_px))


def blend(one: str, other: str, share: float) -> str:
    """One hex colour laid over another at a share, as the reader composites the scrim."""
    if share <= 0:
        return one
    if share >= 1:
        return other
    first = [int(one[at : at + 2], 16) for at in (1, 3, 5)]
    second = [int(other[at : at + 2], 16) for at in (1, 3, 5)]
    return "#" + "".join(
        f"{round(a * (1 - share) + b * share):02x}" for a, b in zip(first, second, strict=True)
    )


def tone_grey(lightness: float) -> str:
    """One quiet cell's OKLab lightness as the grey the reader sees."""
    luminance = min(1.0, max(0.0, lightness)) ** 3
    encoded = (
        12.92 * luminance if luminance <= 0.0031308 else 1.055 * luminance ** (1 / 2.4) - 0.055
    )
    value = round(encoded * 255)
    return f"#{value:02x}{value:02x}{value:02x}"


def frame_share(picture: Picture) -> tuple[float, float, float, float]:
    """The picture's own content frame in file shares `(x0, y0, x1, y1)`.

    A pillarboxed clip states the content inside its bars; the crop uses that frame, never
    the file's edge. A picture that states none is its whole file.
    """
    frame = of(picture).capacity.frame
    return frame if frame is not None else (0.0, 0.0, 1.0, 1.0)


def visible_share(
    picture: Picture,
    box: tuple[int, int, int, int],
    focal: tuple[float, float] | None = None,
) -> tuple[float, float, float, float]:
    """The share of the picture's frame the reader's `cover` crop shows at its focal.

    CSS `object-position` semantics: the focal share of the image meets the same share of
    the box, so the visible window is the frame's span placed at the focal, clamped to the
    frame. `(0.5, 0.5)` is the centred crop a plan without a focal draws.
    """
    capacity = of(picture).capacity
    x0, y0, x1, y1 = frame_share(picture)
    frame_w = max(1e-6, (x1 - x0) * (capacity.px_w or 1))
    frame_h = max(1e-6, (y1 - y0) * (capacity.px_h or 1))
    _left, _top, width, height = box
    scale = max(width / frame_w, height / frame_h)
    span_w = width / scale
    span_h = height / scale
    fx, fy = focal if focal is not None else (0.5, 0.5)
    left = x0 + fx * (frame_w - span_w)
    top = y0 + fy * (frame_h - span_h)
    return (max(x0, left), max(y0, top), min(x1, left + span_w), min(y1, top + span_h))


def samples_under(
    picture: Picture,
    box: tuple[int, int, int, int],
    run: tuple[int, int, int, int],
    *,
    scrim_px: int,
    core_px: int,
    side: str,
    night: str,
    focal: tuple[float, float] | None = None,
) -> list[str]:
    """The backdrop colours under a run's own glyphs, scrim included, one per sample."""
    cells = of(picture).capacity.quiet_cells
    if not cells or len(cells) < 36:
        return []
    capacity = of(picture).capacity
    x0, y0, x1, y1 = frame_share(picture)
    frame_w = max(1e-6, (x1 - x0) * (capacity.px_w or 1))
    frame_h = max(1e-6, (y1 - y0) * (capacity.px_h or 1))
    left, top, width, height = box
    scale = max(width / frame_w, height / frame_h)
    vis = visible_share(picture, box, focal)
    origin_x = left - (vis[0] - x0) * scale
    origin_y = top - (vis[1] - y0) * scale
    x, y, w, h = run
    out: list[str] = []
    for fx in (0.0, 0.25, 0.5, 0.75, 1.0):
        for fy in (0.0, 0.5, 1.0):
            px = x + w * fx
            py = y + h * fy
            share_x = (px - origin_x) / scale / frame_w + x0
            share_y = (py - origin_y) / scale / frame_h + y0
            cell_x = min(5, max(0, int(share_x * 6)))
            cell_y = min(5, max(0, int(share_y * 6)))
            grey = tone_grey(float(cells[cell_y * 6 + cell_x].L))
            along = left + width - px if side == "right" else px - left
            out.append(blend(grey, night, scrim_alpha(along, scrim_px, core_px)))
    return out


def worst(colour: str, backdrops: list[str]) -> float:
    """The lowest contrast the ink reaches anywhere under its run."""
    return min((contrast_ratio(colour, one) for one in backdrops), default=21.0)


__all__ = [
    "BODY_FLOOR",
    "DISPLAY_FLOOR",
    "DISPLAY_PX",
    "blend",
    "frame_share",
    "samples_under",
    "scrim_alpha",
    "tone_grey",
    "visible_share",
    "worst",
]
