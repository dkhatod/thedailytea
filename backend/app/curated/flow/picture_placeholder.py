"""A labelled placeholder plate for a bound source picture the composer cannot draw."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.curated.contracts.blocks import Picture
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style

from .picture_width import shrink_for

if TYPE_CHECKING:
    from .block_parts import BlockContext, Part


def placeholder_part(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    picture: Picture | None,
    w_px: int,
    glue: int,
) -> Part | None:
    """The slot's stated placeholder plate, or None when the slot omits a missing source."""
    if picture is None or primitive.picture_placeholder != "plate":
        return None
    from .block_parts import Part

    shrink = shrink_for(style, primitive, picture)
    width = min(w_px, primitive.max_px if primitive.max_px is not None else w_px)
    width = max(width, min(w_px, primitive.min_px or 0))
    if primitive.ideal_px is not None:
        width = min(width, primitive.ideal_px)
    width = max(1, width)
    return Part(
        type="picture",
        role="picture",
        tone=primitive.tone or "ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width,
        height_px=max(1, round(width * shrink)),
        glue_px=glue,
        alt=picture.label,
        credit=picture.credit,
        picture_item_id=ctx.item.item_id if ctx.item is not None else None,
        picture=picture,
        picture_placeholder=True,
    )


__all__ = ["placeholder_part"]
