"""A screen's picture at the size it prints: the rendition, the window and the scale (G44/G46).

The wall and the feature page both print a video's still big, and both used to print the file the
payload happened to name: the 320 px `mqdefault` at 320 px, while the host published four forms up
to 1280 x 720. The result measured on 1 Dec: the feature's still 320 px wide on a 646 px measure,
and no wall screen taller than the 320 file's 180 px, so no screen could dominate a 1019 px page.

The engine already has the one negotiation a page asks with — `flow.picture_width`: a box at the
style's density, the smallest form whose own pixels hold it, and its content box (a 4:3 form's bars
are not picture). This module is that call for the two pages that print a screen, so the wall and
the feature cannot disagree about which file a box gets and neither keeps a ceiling of its own.

Nothing here names a desk, a source or a form. A page states a cell; the material offers its
ladder; the answer is what fits, and every number it used is stated in a reason.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from app.curated.contracts.common import Box, Reason
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.page_plan import PictureRendition as PrintedRendition
from app.curated.contracts.picture_crop_rules import subject_trust
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_scale import PictureScale, stated
from app.curated.contracts.shots import Ask, ask
from app.curated.contracts.style import Style
from app.curated.contracts.type_ground import visible_share

from .picture_width import need_px, negotiated, offered, rendition_reasons, stated_at


@dataclass(frozen=True)
class Screen:
    """One picture as a page prints it: where it draws, which file, and what it claims."""

    #: The box the picture prints in, already centred inside the cell it was offered.
    x: int
    y: int
    w: int
    h: int
    #: The address of the file the box asks for: a form of the source's ladder, not the one named.
    src: str
    #: What the picture claims: its own pixels, the factor it draws at, its fit and its role.
    scale: PictureScale
    #: Where the file's own subject sits, when the facts state one and a shot placed it.
    focal: tuple[float, float] | None = None
    reasons: tuple[Reason, ...] = field(default_factory=tuple)


def at(
    style: Style,
    item: ItemFacts,
    cell: tuple[int, int, int, int],
    *,
    max_factor: float = 1.0,
    density: float | None = None,
) -> Screen | None:
    """The picture for one cell: the form that holds the box, at the pixels it claims.

    Three asks, in order, and each one may shrink the box — the layout changes to the material and
    the picture is never stretched (ADR-0121):

    1. **The material's ceiling.** The largest form the source publishes, times the row's
       `max_factor`, bounds the box: a screen draws no more than a copy exists for.
    2. **The box at the style's density.** `negotiated` returns the picture restated at the
       smallest form whose own pixels hold the box (its content box, so a 4:3 form prints its 16:9
       picture and the reader's cover crop takes the bars). A source with no form big enough keeps
       what it has and the reason says so (`rendition.below_density`), never a silent upscale.
    3. **The shot**, when the facts state a subject: `shots.ask` places the window and states
       `shot.chosen` with its basis. A still with no stated subject offers only its whole frame,
       so nothing is asked and no refusal is invented.

    `None` when the item prints no picture at all.
    """
    picture = item.picture
    if picture is None or not (picture.url or "").strip():
        return None
    per_px = style.picture_density if density is None else density
    x, y, width, height = cell
    if width < 1 or height < 1:
        return None
    ceiling = of(offered(picture)).capacity
    box_w = min(width, max(1, round((ceiling.px_w or width) * max_factor)))
    box_h = min(height, max(1, round((content_h(ceiling) or height) * max_factor)))
    written = negotiated(picture, Box(0, 0, box_w, box_h), density=per_px)
    addresses = {picture.url} | {one.url for one in of(picture).renditions}
    if written.url not in addresses:
        # A printed picture is one of its item's OWN stated addresses (§2.10): a host that resamples
        # a width hands back an address nobody stated (,w_900, for a picture the facts hold at
        # ,w_450,), so the screen keeps the largest stated form that holds the box and says which
        # address it refused.
        refused = written.url
        written = _stated_form(picture, (box_w, box_h), per_px)
        reasons_unstated = (refused, written.url)
    else:
        reasons_unstated = None
    capacity = of(written).capacity
    # The negotiation's answer may still fall short of the box (no form holds it, or a picture the
    # source states no pixels for): the box takes what the file holds, and the reason says which.
    box_w = min(box_w, max(1, round((capacity.px_w or box_w) * max_factor)))
    box_h = min(box_h, max(1, round((content_h(capacity) or box_h) * max_factor)))
    box = Box(x + (width - box_w) // 2, y + (height - box_h) // 2, box_w, box_h)
    scale = stated(
        (capacity.px_w, capacity.px_h),
        (box.w, box.h),
        fit="cover",
        role="detail",
    )
    window = visible_share(written, box)
    need = need_px((box.w, box.h), window, per_px)
    reasons: list[Reason] = list(
        rendition_reasons(
            written,
            PrintedRendition(
                w_px=capacity.px_w or 0,
                h_px=capacity.px_h or 0,
                box_px=(box.w, box.h),
                content_box=capacity.frame,
            ),
            need,
            per_px,
        )
    )
    if reasons_unstated is not None:
        refused, kept = reasons_unstated
        reasons.append(
            Reason(
                kind="art",
                code="art.rendition.unstated_address",
                params={
                    "refused": (refused or "").rsplit("/", 1)[-1][:60],
                    "kept": (kept or "").rsplit("/", 1)[-1][:60],
                    "box": f"{box_w}x{box_h}",
                },
            )
        )
    focal: tuple[float, float] | None = None
    if subject_trust(written).trusted:
        choice = ask(
            written,
            Ask(
                aspect=box.w / max(1, box.h),
                prefer=tuple(style.shot_rules.prefer),
                fill=False,
            ),
        )
        reasons.extend(choice.reasons)
        focal = choice.focal
    return Screen(
        x=box.x,
        y=box.y,
        w=box.w,
        h=box.h,
        src=written.url or picture.url or "",
        scale=scale,
        focal=focal,
        reasons=tuple(reasons),
    )


def _stated_form(picture: Picture, box: tuple[int, int], density: float) -> Picture:
    """The picture at the smallest STATED form whose own content holds the box, else its largest.

    Only the forms the facts state (`PictureFacts.renditions`, derived from the source's own
    published ladder) are candidates, so the address a page prints is always one of the item's.
    A picture that states no form keeps the address it has.
    """
    renditions = sorted(of(picture).renditions, key=lambda one: one.w_px * one.h_px)
    if not renditions:
        return picture
    want = (math.ceil(box[0] * density), math.ceil(box[1] * density))
    held = next(
        (
            one
            for one in renditions
            if one.content_px[0] >= want[0] and one.content_px[1] >= want[1]
        ),
        None,
    )
    return stated_at(picture, held or renditions[-1])


def content_h(capacity: object) -> int | None:
    """The picture's own content height in px: a letterboxed form's bars are not picture."""
    px_h = getattr(capacity, "px_h", None)
    if not isinstance(px_h, int) or px_h <= 0:
        return None
    frame = getattr(capacity, "frame", None)
    if isinstance(frame, tuple) and len(frame) == 4:
        return max(1, round(px_h * (frame[3] - frame[1])))
    return px_h
