"""Offer a read's own next picture the empty column beside its closing words."""

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from .page_offers import own_picture, own_picture_reason


def side_picture(
    page: Page,
    frame: Frame,
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    story: str,
    *,
    printed_end: int,
    end_x: int,
    used: set[str],
    type_scale: TypeScale | None,
    min_px: int,
    empty_floor: float,
) -> tuple[list[Primitive], str, Reason] | None:
    """Ask only an entirely vacant column after the end mark, never over existing ink."""
    if len(frame.columns_px) < 2:
        return None
    top = frame.margin_top_px
    foot = frame.height_px - frame.margin_bottom_px
    field_width = frame.width_px - frame.margin_left_px - frame.margin_right_px
    height = foot - top
    x = frame.margin_left_px
    for width in frame.columns_px:
        left = x
        x += width + frame.gutter_px
        # A picture in the preceding column would read before the words it follows.
        if left <= end_x or width / field_width <= empty_floor:
            continue
        if any(
            p.x_px < left + width
            and p.x_px + p.w_px > left
            and p.y_px < foot
            and p.y_px + p.h_px > top
            for p in page.primitives
        ):
            continue
        offer = own_picture(
            style,
            cuts,
            facts,
            story,
            printed_end=printed_end,
            top=top,
            width=width,
            used=used,
            type_scale=type_scale,
            min_px=min_px,
            max_px=height,
        )
        if offer is None:
            continue
        parts, depth, source = offer
        parts = [p.model_copy(update={"x_px": p.x_px + left}) for p in parts]
        before = width / field_width
        after = before * max(0, height - depth) / height
        reason = own_picture_reason(story, page.n, depth, before, after)
        reason = reason.model_copy(
            update={"params": {**reason.params, "slot": "side_column", "empty_floor": empty_floor}}
        )
        return parts, source, reason
    return None
