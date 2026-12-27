"""The hidden-subject rule: type may cross a figure only when the plan draws the figure in front."""

from __future__ import annotations

from app.curated.contracts.picture_facts import of

from ..geometry import Box
from ..piece import TITLE_ROLES
from .art_finding import picture_record, pictures_under, row
from .subject import _window

ART_TYPE_ROLES: tuple[str, ...] = (*TITLE_ROLES, "numeral")


def hidden(ctx) -> list:
    """Every type or numeral box that covers a measured subject the page does not draw in front."""
    rows = []
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            if primitive.role not in ART_TYPE_ROLES or primitive.type not in ("text", "rows"):
                continue
            run = Box(
                primitive.x_px,
                primitive.y_px,
                primitive.w_px,
                primitive.h_px,
                primitive,
            )
            for picture, picture_box in pictures_under(page, run):
                record = picture_record(ctx, picture)
                facts = of(record) if record is not None else None
                subject = facts.capacity.subject if facts is not None else None
                if facts is None or subject is None or subject.box is None:
                    continue
                if _figure_in_front(page, primitive, picture, run):
                    continue
                covered = _covered_box(record, picture_box, subject.box)
                if covered is None:
                    continue
                across, down = covered.overlap_px(run)
                if across <= 0 or down <= 0:
                    continue
                share = (across * down) / max(1, covered.w * covered.h)
                if share <= ctx.art.subject_cover_share:
                    continue
                rows.append(
                    row(
                        ctx,
                        "hidden.over_subject",
                        page.n,
                        item=primitive.item_id or picture.picture_item_id or "",
                        role=primitive.role,
                        share=round(share, 3),
                        allowed=ctx.art.subject_cover_share,
                    )
                )
    return rows


def _figure_in_front(page, text, picture, run: Box) -> bool:
    """Whether the plan draws this picture's masked or cut figure above the type, overlapping it.

    A subject mask fact alone is not permission: the u2netp pass states one on every figure, so
    the exemption must be the drawn stack (a mask/cut-out clip at a higher z over the text box).
    """
    text_z = getattr(text, "z", None) or 0
    for other in getattr(page, "primitives", ()):
        if getattr(other, "type", None) != "picture":
            continue
        clip = getattr(other, "clip", None)
        if clip is None or getattr(clip, "by", None) == "shape":
            continue
        if not (getattr(other, "z", None) or 0) > text_z:
            continue
        if not _same_picture(other, picture):
            continue
        box = Box(other.x_px, other.y_px, other.w_px, other.h_px, other)
        across, down = box.overlap_px(run)
        if across > 0 and down > 0:
            return True
    return False


def _same_picture(one, other) -> bool:
    """Whether two primitives draw the same picture: same address or same owning item."""
    if one is other:
        return True
    src = getattr(one, "src", None)
    if src and src == getattr(other, "src", None):
        return True
    owner = getattr(one, "picture_item_id", None)
    return bool(owner and owner == getattr(other, "picture_item_id", None))


def _covered_box(record, box: Box, share):
    """A subject's box, in page pixels, for the crop the reader actually draws."""
    window = _window(record, box)
    if window is None:
        return None
    x0, y0, x1, y1 = window
    span_x = max(1e-9, x1 - x0)
    span_y = max(1e-9, y1 - y0)
    sx0, sy0, sx1, sy1 = share
    if sx1 <= x0 or sx0 >= x1 or sy1 <= y0 or sy0 >= y1:
        return None
    left = box.x + (max(sx0, x0) - x0) / span_x * box.w
    right = box.x + (min(sx1, x1) - x0) / span_x * box.w
    top = box.y + (max(sy0, y0) - y0) / span_y * box.h
    bottom = box.y + (min(sy1, y1) - y0) / span_y * box.h
    return Box(int(left), int(top), int(right - left), int(bottom - top))


__all__ = ["ART_TYPE_ROLES", "hidden"]
