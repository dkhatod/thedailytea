"""One sampler for type on art: the composer and the judge read the same ground.

The rule a page states is measured once — the picture's own quiet cells under the glyph
run, through the reader's centred `cover` crop of the picture's stated frame, composited
with the scrim the plan draws (a solid core, then a fade). The composer measures with
these functions and the art judge measures with them too (ORDER.md P2, J1), so a box
cannot pass one and fail the other.

The sampler lives in the contracts layer because both sides read it: `flow` may import
`contracts`, and the critic may import `contracts` and never the flow
(`pyproject.toml`, "The curated critic reads only the contracts, never the flow").
"""

from __future__ import annotations

from app.curated.contracts.common import Box, contrast_ratio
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
    box: Box,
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
    scale = max(box.w / frame_w, box.h / frame_h)
    # The window is a share of the picture's frame, so every term stays in shares: the
    # box span in pixels is `width / scale`, and dividing by the frame's own width gives
    # the share. (The L2.6 window mixed shares and pixels and returned nonsense.)
    span_w = (box.w / scale) / frame_w
    span_h = (box.h / scale) / frame_h
    fx, fy = focal if focal is not None else (0.5, 0.5)
    left = x0 + fx * ((x1 - x0) - span_w)
    top = y0 + fy * ((y1 - y0) - span_h)
    return (max(x0, left), max(y0, top), min(x1, left + span_w), min(y1, top + span_h))


def samples_under(
    picture: Picture,
    box: Box,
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
    vis = visible_share(picture, box, focal)
    # The reader's cover crop maps the visible window's shares onto the box: a box pixel
    # is a share of the window, never a raw frame coordinate (the L2.6 origin was off by
    # the frame's pixel width).
    span_x = max(1e-9, vis[2] - vis[0])
    span_y = max(1e-9, vis[3] - vis[1])
    x, y, w, h = run
    out: list[str] = []
    for fx in (0.0, 0.25, 0.5, 0.75, 1.0):
        for fy in (0.0, 0.5, 1.0):
            px = x + w * fx
            py = y + h * fy
            share_x = vis[0] + ((px - box.x) / max(1e-9, box.w)) * span_x
            share_y = vis[1] + ((py - box.y) / max(1e-9, box.h)) * span_y
            cell_x = min(5, max(0, int(share_x * 6)))
            cell_y = min(5, max(0, int(share_y * 6)))
            grey = tone_grey(float(cells[cell_y * 6 + cell_x].L))
            if side == "top":
                along = py - box.y
            elif side == "bottom":
                along = box.bottom - py
            elif side == "right":
                along = box.right - px
            else:
                along = px - box.x
            out.append(blend(grey, night, scrim_alpha(along, scrim_px, core_px)))
    return out


def printed_ink(
    ink: str,
    back: str,
    *,
    opacity: float | None = None,
    blend_mode: str | None = None,
) -> str:
    """The colour a reader sees where a run's ink meets its ground.

    `opacity` composites the ink over the ground (the page's own alpha); `blend="multiply"` is
    an **overprint**, the one ink behaviour the vocabulary accepts beside a knockout, so the
    printed colour is the product of the two inks. A critic that measured the stated hex and
    not this colour would pass a run the reader cannot read (ADR-0122, art-direction §2).
    """
    printed = ink
    if blend_mode == "multiply":
        channels = [
            round(int(ink[at : at + 2], 16) * int(back[at : at + 2], 16) / 255) for at in (1, 3, 5)
        ]
        printed = "#" + "".join(f"{min(255, max(0, one)):02x}" for one in channels)
    if opacity is not None and opacity < 1.0:
        printed = blend(back, printed, opacity)
    return printed


def worst(colour: str, backdrops: list[str]) -> float:
    """The lowest contrast the ink reaches anywhere under its run."""
    return min((contrast_ratio(colour, one) for one in backdrops), default=21.0)


__all__ = [
    "BODY_FLOOR",
    "DISPLAY_FLOOR",
    "DISPLAY_PX",
    "blend",
    "frame_share",
    "printed_ink",
    "samples_under",
    "scrim_alpha",
    "tone_grey",
    "visible_share",
    "worst",
]
