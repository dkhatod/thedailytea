"""A picture's shape and the width it is drawn at: its slot, its limits, its pixels.

The style states the slot (`min_px`, `ideal_px`, `max_px`, `scale_step`), the edition states
the scale, and the art states its own pixels; this module is the one place the three are
solved into a drawn width and the `picture_scale` fact that says what it claims. `blocks`
builds the part; it does not know how wide the part may be.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.curated.contracts.facts import Picture
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_scale import (
    PictureScale,
    allowed_limit,
    fit_width,
    stated,
)
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style

if TYPE_CHECKING:
    from .blocks import BlockContext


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
    style: Style,
    primitive: StylePrimitive,
    picture: Picture,
    width: int,
    height: int,
) -> PictureScale:
    """The drawn px ÷ native px fact, with the basis and the fit mode it used."""
    return stated(
        (of(picture).capacity.px_w, of(picture).capacity.px_h),
        (width, height),
        fit=primitive.picture_fit,
        role=primitive.picture_role,
        treatment=primitive.picture_treatment,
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
) -> int:
    """A picture's drawn width: its slot, its limits, the scale and its pixel truth.

    The width is the slot's, clamped by the block's `min_px`/`ideal_px`/`max_px`, moved by the
    edition's scale, and clamped to the slot again (page kit §5a, §7.1). A detail's own
    pixels are its ceiling; a ground's ceiling comes from the style and its named treatment.
    Zero when nothing fills it.
    """
    picture = context_picture(ctx)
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
    stated = of(picture).capacity.aspect_label
    if stated is None and of(picture).capacity.px_w and of(picture).capacity.px_h:
        stated = f"{of(picture).capacity.px_w}:{of(picture).capacity.px_h}"
    return style.aspect_for(picture.kind, stated)


def _shrink(aspect: str | None) -> float:
    """A shape's height over its width, from `"3:2"`. A picture without one is square."""
    if aspect is None:
        return 1.0
    across, down = (int(side) for side in aspect.split(":"))
    return down / across
