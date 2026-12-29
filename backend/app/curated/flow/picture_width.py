"""A picture's shape and the width it is drawn at: its slot, its limits, its pixels.

The style states the slot (`min_px`, `ideal_px`, `max_px`, `scale_step`), the edition states
the scale, and the art states its own pixels; this module is the one place the three are
solved into a drawn width and the `picture_scale` fact that says what it claims. `blocks`
builds the part; it does not know how wide the part may be.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from app.curated.contracts.common import Box, Reason
from app.curated.contracts.facts import Picture
from app.curated.contracts.page_plan import PictureRendition as PrintedRendition
from app.curated.contracts.picture_facts import (
    PictureCapacity,
    PictureRendition,
    aspect_label_of,
    content_size,
    of,
    shape_of,
)
from app.curated.contracts.picture_scale import (
    PictureScale,
    allowed_limit,
    fit_width,
    stated,
)
from app.curated.contracts.renditions import exact_sized, provable, rule_for
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.contracts.type_ground import visible_share

if TYPE_CHECKING:
    from .block_parts import BlockContext


def context_picture(ctx: BlockContext) -> Picture | None:
    """The picture a block prints: the one its context states, or the item's own.

    A stated picture that is None means "none": the lead's opener is told it may not repeat
    the cover's picture, and a lead with one picture prints no art at all (§8.0).
    """
    if ctx.picture_stated:
        return ctx.picture
    return ctx.picture or (ctx.item.picture if ctx.item is not None else None)


def _scale_template(style: Style, primitive: StylePrimitive, picture: Picture) -> PictureScale:
    """The scale fact's vocabulary before its drawn width is known."""
    return stated(
        (of(picture).capacity.px_w, of(picture).capacity.px_h),
        fit=primitive.picture_fit,
        role=primitive.picture_role,
        treatment=primitive.picture_treatment,
    )


def picture_scale(
    style: Style, primitive: StylePrimitive, picture: Picture, width: int, height: int
) -> PictureScale:
    """The drawn px ÷ native px fact, with the basis and the fit mode it used."""
    return stated(
        (of(picture).capacity.px_w, of(picture).capacity.px_h),
        (width, height),
        fit=primitive.picture_fit,
        role=primitive.picture_role,
        treatment=primitive.picture_treatment,
        facts=of(picture),
    )


def shrink_for(style: Style, primitive: StylePrimitive, picture: Picture) -> float:
    """The box's height/width: the picture's stated aspect, less an authored crop."""
    shrink = _shrink(aspect_of(style, picture))
    if primitive.crop is not None:
        shrink *= 1 - primitive.crop
    return shrink


def grow_to(
    style: Style,
    primitive: StylePrimitive,
    picture: Picture,
    width: int,
    shrink: float,
) -> int | None:
    """The widest a head's picture may become (§7.5 step 2, §5a), inside its pixel truth.

    `flow.js`'s `most = Math.min(ceiling, Math.round(base * GROW[kind]))` still sets the
    style's ceiling; the picture's own tolerance is the other ceiling. A detail never grows
    past native pixels, and a treated ground never past its style's factor.
    """
    if primitive.scale_step == 0 or picture.kind is None:
        return None
    stretch = style.stretch_for(picture.kind)
    if stretch is None or stretch.column_fixed:
        return None
    base = primitive.ideal_px if primitive.ideal_px is not None else width
    ceiling = primitive.max_px if primitive.max_px is not None else base
    most = max(min(ceiling, round(base * stretch.grow)), width)
    template = _scale_template(style, primitive, picture)
    if template.native_px is None:
        return most
    limit = allowed_limit(template, style.picture_tolerances)
    return max(width, min(most, fit_width(most, shrink, template.native_px, limit, template.fit)))


def picture_width(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    shrink: float | None = None,
    *,
    picture: Picture | None = None,
) -> int:
    """A picture's drawn width: its slot, its limits, the scale and its pixel truth.

    The width is the slot's, clamped by the block's `min_px`/`ideal_px`/`max_px`, moved by the
    edition's scale, and clamped to the slot again (page kit §5a, §7.1). A detail's own
    pixels are its ceiling; a ground's ceiling comes from the style and its named treatment.
    Zero when nothing fills it.

    `picture` is the picture whose pixels bound the width, when the caller holds one: a plate
    asks for the width the biggest rendition it is offered can hold, then chooses among them
    (`smallest_that_holds`), so the smallest form's pixels never cap the box (YT1).
    """
    picture = picture or context_picture(ctx)
    if picture is None:
        return 0
    if ctx.picture_span_px:
        # An opener row states the span; the picture's own pixels bound it (no upscale), so a
        # span the file cannot fill is refused by the row, not faked here (M4, ruling 4).
        return max(0, min(ctx.picture_span_px, w_px))
    width = min(w_px, primitive.max_px if primitive.max_px is not None else w_px)
    width = max(width, primitive.min_px or 0)
    if primitive.ideal_px is not None:
        width = min(width, primitive.ideal_px)
    width = _scaled(style, primitive, width, ctx.scale)
    template = _scale_template(style, primitive, picture)
    if template.native_px is not None:
        shrink = shrink_for(style, primitive, picture) if shrink is None else shrink
        limit = allowed_limit(template, style.picture_tolerances)
        width = fit_width(width, shrink, template.native_px, limit, template.fit)
    return min(width, w_px)


def _scaled(style: Style, primitive: StylePrimitive, width: int, scale: float) -> int:
    """A picture's width at the edition's scale, inside the slot's own limits."""
    step = primitive.scale_step
    if step is None:
        step = style.picture_step()
    if step == 0 or scale == 0:
        return width
    scaled = round(width * (1 + step * scale))
    low = primitive.min_px or 0
    high = primitive.max_px if primitive.max_px is not None else width
    return max(low, min(scaled, high))


def aspect_of(style: Style, picture: Picture) -> str:
    """A picture's shape: what its facts state, else its kind's style row (§5a).

    The facts state an aspect when the source did, and `px_w`/`px_h` when ingest measured the
    image; a picture that states neither takes the shape the style gives its kind, and a kind
    the style does not describe takes the row for an unstated picture. The engine never
    refuses a real day for an unsized picture (28 of 120 in the corpus have no size).
    """
    capacity = of(picture).capacity
    width, height = content_size(capacity)
    if capacity.frame is not None and width is not None and height is not None:
        stated = f"{width}:{height}"
    else:
        stated = capacity.aspect_label
        if stated is None and width is not None and height is not None:
            stated = f"{width}:{height}"
    return style.aspect_for(picture.kind, stated)


def offered(picture: Picture) -> Picture:
    """The picture at the largest pixels it is offered at: the box a plate may fill.

    A picture that states renditions holds several files of one shot. The slot's width must be
    solved against the biggest, else the smallest form's pixels cap the box and the chooser can
    never pick a larger form — the 320 px still that printed at 320 px on every page (YT1).
    """
    renditions = of(picture).renditions
    if len(renditions) < 2:
        return picture
    return stated_at(picture, max(renditions, key=lambda one: one.w_px * one.h_px))


def negotiated(
    picture: Picture,
    box: Box,
    *,
    density: float,
    focal: tuple[float, float] | None = None,
) -> Picture:
    """The picture at the rendition that holds this box's shot: the one call every builder makes.

    The builders all know their box before they state a scale (a body plate, an exhibit's frame, a
    form's cell), and the shot the reader sees is that box covered from the picture's frame
    (`type_ground.visible_share`). One negotiation, three builders, so no form prints a file it
    could have had bigger (ADR-0121 §3, D160/D164).

    `density` is the style's `picture_density` row — the pixels a page asks per printed pixel
    (design §13's twice-CSS target). It is the caller's to read from the style; this module keeps no
    taste number of its own.
    """
    window = visible_share(picture, box, focal)
    return smallest_that_holds(picture, (box.w, box.h), window, density)


def smallest_that_holds(
    picture: Picture,
    box: tuple[int, int],
    window: tuple[float, float, float, float] | None = None,
    density: float = 1.0,
) -> Picture:
    """The picture at the smallest rendition whose own pixels hold the printed box (D148, D160).

    `window` is the shot the page prints, in the picture's frame shares — the reader's cover crop
    (`type_ground.visible_share`) or a whole fit (`frame_share`). Only that window's pixels have to
    hold the box: a 400 px box cut from the middle tenth of a still needs 4 000 px of width from
    the file, while the same box showing the whole frame needs 400. None is the whole picture: the
    content's own pixels are measured, and a letterboxed form's bars are never counted as picture.

    `density` is the pixels asked per printed pixel: at 2 the ask is the box twice over. A picture
    that offers no rendition large enough keeps the rendition it is, and the caller states the
    shortfall (`rendition.below_density`); the page never silently prints a smaller file than the
    shot it drew (D187).
    """
    need = need_px(box, window, density)
    exact = exact_rendition(picture, need)
    # **The page prints only an address the reader's route can prove** (the architectural rule for
    # pictures, 3 Dec 2026). A rewritten address answers a base64 signature host with a 404 and the
    # reader sees a dashed box, so an ask that cannot be rebuilt from the stated address falls back
    # down a ladder, biggest first: the exact ask, then a form the host publishes, then the address
    # the item stated. What prints is always provable; when the provable file is too small for the
    # box, the caller states the shortfall rather than spilling the layout.
    if exact is not None and provable(picture.url, exact.url):
        return stated_at(picture, exact)
    renditions = of(picture).renditions
    if not renditions:
        return picture
    # The ask is the box at the style's density; the window then divides it inside `_holds`.
    asked = (math.ceil(box[0] * density), math.ceil(box[1] * density))
    ordered = sorted(renditions, key=lambda one: one.w_px * one.h_px)
    proven = [one for one in ordered if provable(picture.url, one.url)]
    pool = proven or ordered
    chosen = next((one for one in pool if _holds(one, asked[0], asked[1], window)), pool[-1])
    return stated_at(picture, chosen)


def need_px(
    box: tuple[int, int],
    window: tuple[float, float, float, float] | None,
    density: float,
) -> tuple[int, int]:
    """The source pixels the shot must have: the printed box at the style's density, per share.

    One rule, read twice: the chooser asks for these pixels and the plan states the shortfall
    against them (`rendition.below_density`), so the ask and the reason cannot drift.
    """
    if window is None:
        x0, y0, x1, y1 = (0.0, 0.0, 1.0, 1.0)
    else:
        x0, y0, x1, y1 = window
    return (
        math.ceil(box[0] * density / max(1e-6, x1 - x0)),
        math.ceil(box[1] * density / max(1e-6, y1 - y0)),
    )


def exact_rendition(picture: Picture, need: tuple[int, int]) -> PictureRendition | None:
    """The same picture at exactly the width this shot needs, for a host that resamples (D164).

    A CDN that takes a width is asked for the pixels the page prints — no ladder, no waste. The
    request keeps the picture's own aspect, and a host whose rule names a two-number size has the
    second number scaled to match. `None` when this host takes no width (the stated ladder answers).
    """
    capacity = of(picture).capacity
    if not capacity.px_w or not capacity.px_h:
        return None
    want = max(need[0], math.ceil(need[1] * capacity.px_w / capacity.px_h))
    sized = exact_sized(picture.url, want)
    if sized is None or sized[0] == picture.url:
        return None
    address, width = sized
    return PictureRendition(
        url=address, w_px=width, h_px=max(1, round(width * capacity.px_h / capacity.px_w))
    )


def _holds(
    rendition: PictureRendition,
    width: int,
    height: int,
    window: tuple[float, float, float, float] | None,
) -> bool:
    """Whether a rendition's own pixels hold a printed box, both directions.

    Without a window the shot is the whole picture, measured inside its content box (a 4:3 form's
    bars are not picture). With one, the source pixels are the file's span the window names.
    """
    if window is None:
        content_w, content_h = rendition.content_px
        return content_w >= width and content_h >= height
    x0, y0, x1, y1 = window
    return rendition.w_px * (x1 - x0) >= width and rendition.h_px * (y1 - y0) >= height


def _pillar_columns(
    capacity: PictureCapacity, rendition: PictureRendition
) -> tuple[float, float] | None:
    """The video's pillar as columns of the file this rendition is, or `None` for no pillar.

    The columns are shares of the file that stated them; a file of another proportion holds the
    same portrait at the same height across another share of its width, rescaled about the centre
    (a 4:3 form carries the clip over 42 % of its width where the 16:9 form carries it over 32 %).
    """
    if capacity.frame is None or capacity.bars not in ("pillar", "both"):
        return None
    if not capacity.px_w or not capacity.px_h:
        return None
    x0, _y0, x1, _y1 = capacity.frame
    scale = (capacity.px_w / capacity.px_h) / (rendition.w_px / rendition.h_px)
    return (round(0.5 + (x0 - 0.5) * scale, 3), round(0.5 + (x1 - 0.5) * scale, 3))


def stated_at(picture: Picture, rendition: PictureRendition) -> Picture:
    """The same picture restated at one rendition: its file, its pixels and its content box.

    The content box becomes the picture's own `frame`, which `type_ground.frame_share` already
    reads (ADR-0116's pillarbox rule), and the aspect the page draws is the content's, so a 4:3
    file prints its 16:9 picture and the reader's `cover` crop takes the bars.
    """
    facts = of(picture)
    before = facts.capacity
    frame, bars = rendition.content_box, "letter" if rendition.content_box is not None else None
    columns = _pillar_columns(before, rendition)
    if columns is not None:
        # A short is a 9:16 portrait at the file's full height, whatever form carries it: a 4:3
        # form holds it pillarboxed at that height, not letterboxed as a landscape video is.
        frame = (columns[0], 0.0, columns[1], 1.0)
        bars = "pillar"
    capacity = before.model_copy(
        update={"px_w": rendition.w_px, "px_h": rendition.h_px, "frame": frame, "bars": bars}
    )
    content_w, content_h = content_size(capacity)
    if content_w is None or content_h is None:  # the rendition just set both
        raise ValueError("a printed rendition has a size")
    capacity = capacity.model_copy(update={"aspect_label": aspect_label_of(content_w, content_h)})
    capacity = capacity.model_copy(update={"shape": shape_of(capacity)})
    return picture.model_copy(
        update={
            "url": rendition.url,
            "facts": facts.model_copy(update={"capacity": capacity}),
        }
    )


def rendition_reasons(
    picture: Picture,
    stated: PrintedRendition,
    need: tuple[int, int],
    density: float,
) -> tuple[Reason, ...]:
    """Why this size, naming the parameters: the host rule, the density, and any form that fell out.

    The printed file's own pixels against the pixels the style asked for (`have` / `need`), the
    host rule row that answered, and — when the file is under the ask — `rendition.below_density`.
    When a size the source publishes answered nothing (`facts.absent`) and would have been chosen
    for this ask, `rendition.fallback {from, to, status}` says which one fell out. One call, every
    builder: the reasons cannot disagree with the choice they describe (ADR-0121 §4, D187).
    """
    rule = rule_for(picture.url)
    have = (stated.w_px, stated.h_px)
    out: list[Reason] = [
        Reason(
            kind="art",
            code="art.rendition.below_density" if _short(stated, need) else "art.rendition",
            params={
                "rule": rule.id if rule is not None else "stated",
                "have": f"{have[0]}x{have[1]}",
                "need": f"{need[0]}x{need[1]}",
                "density": density,
                "box": f"{stated.box_px[0]}x{stated.box_px[1]}",
            },
        )
    ]
    fell_out = _fallback(picture, need)
    if fell_out is not None:
        out.append(
            Reason(
                kind="art",
                code="art.rendition.fallback",
                params={
                    "from": _tail(fell_out.url),
                    "to": _tail(picture.url),
                    "status": "404",
                    "need": f"{need[0]}x{need[1]}",
                },
            )
        )
    return tuple(out)


def _fallback(picture: Picture, need: tuple[int, int]) -> PictureRendition | None:
    """The smallest published size that answered nothing and would have held this ask, if any."""
    held = [
        one
        for one in of(picture).absent
        if one.content_px[0] >= need[0] and one.content_px[1] >= need[1]
    ]
    return min(held, key=lambda one: one.w_px * one.h_px) if held else None


def _tail(url: str | None) -> str:
    """The last path segment of an address, never a whole url (a log names no address)."""
    return (url or "").rsplit("/", 1)[-1] or "none"


def _short(rendition: PrintedRendition, need: tuple[int, int]) -> bool:
    """Whether the printed file is under the pixels the style's density asked for."""
    if rendition.content_box is None:
        content_w, content_h = rendition.w_px, rendition.h_px
    else:
        x0, y0, x1, y1 = rendition.content_box
        content_w = round(rendition.w_px * (x1 - x0))
        content_h = round(rendition.h_px * (y1 - y0))
    return content_w < need[0] or content_h < need[1]


def rendition_of(picture: Picture, box: tuple[int, int]) -> PrintedRendition | None:
    """The plan's statement of the size this picture prints at, and the box it had to hold.

    The rendition the picture now holds when one names it; otherwise the size its facts state, so
    every sized picture can say whether its file reaches the density the style asked for. None only
    for a picture that states no size at all — nothing was measured, so nothing is claimed.
    """
    for one in of(picture).renditions:
        if one.url == picture.url:
            return PrintedRendition(
                w_px=one.w_px, h_px=one.h_px, box_px=box, content_box=one.content_box
            )
    capacity = of(picture).capacity
    if capacity.px_w and capacity.px_h:
        return PrintedRendition(
            w_px=capacity.px_w,
            h_px=capacity.px_h,
            box_px=box,
            content_box=capacity.frame,
        )
    return None


def _shrink(aspect: str | None) -> float:
    """A shape's height over its width, from `"3:2"`. A picture without one is square."""
    if aspect is None:
        return 1.0
    across, down = (int(side) for side in aspect.split(":"))
    return down / across
