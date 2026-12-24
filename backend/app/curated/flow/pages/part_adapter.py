"""A page procedure's primitives as the parts a section carries (the one adapter).

`flow/wall.py` and `flow/feature_page.py` draw a page: their output is the page plan's own
`Primitive`, because that is what the reader draws. A desk, though, is built as **sections**, and
a section carries the block renderer's `Part`/`Item` — two shapes of one thing. This module is
the single translation between them, so a new page procedure never has to learn the section
model, and no section learns a procedure's vocabulary.

**The coordinate contract, stated once.** A page procedure draws in **page space**: its
primitives carry the x the reader draws, from the page's left edge (0) to its right edge. A
section, though, is poured into the **content box**, so the pour adds the frame's left margin
to every part it places. This module is the one conversion: `parts_of(primitives, origin_x)`
takes the page-space x and subtracts the content origin, so a part's x is *content space* and
the page shows exactly what the procedure measured. A bleed primitive (x 0) therefore converts
to a negative x on purpose — it starts before the content box — and the section states that
with `bleed=True` on the item, so nothing reads it as a mistake.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from app.curated.contracts.page_plan import Primitive

from ..block_parts import Part
from ..columns import Item
from ..draw import Drawn

#: The role a part draws in, from the primitive's own role: the reader's name is the part's.
_ROLE = {
    "picture": "picture",
    "rule": "rule",
    "folio": "folio",
    "title": "title",
    "label": "label",
    "body": "body",
    "credit": "credit",
    "deck": "deck",
    "numeral": "numeral",
}


def part_of(primitive: Primitive, *, origin_x: int = 0, origin_y: int = 0) -> Part:
    """One page primitive as the part a block renderer would have measured."""
    return Part(
        # A page primitive's own kind, both ways: a shape that came back as `text` lost the
        # geometry it was drawn with (ADR-0122 item 1; FD1b's review, 2 Dec).
        type=(
            "picture"
            if primitive.type == "picture"
            else "rule"
            if primitive.type == "rule"
            else "shape"
            if primitive.type == "shape"
            else "text"
        ),
        drawn=Drawn(shape=tuple(primitive.shape)) if primitive.type == "shape" else None,
        role=_ROLE.get(primitive.role, "body"),  # type: ignore[arg-type]
        tone=primitive.tone,
        cut=primitive.cut or "",
        size_px=primitive.size_px or 0,
        # A line height is a type measurement, so it keeps the fraction the plan states
        # (`contracts.common.TypePx`); only a box coordinate is a whole pixel.
        line_px=primitive.line_px or 0,
        w_px=primitive.w_px,
        height_px=primitive.h_px,
        caps=primitive.caps,
        tracking_px=primitive.tracking_px,
        group_id=primitive.group_id,
        x_px=primitive.x_px - origin_x,
        y_px=primitive.y_px - origin_y,
        lines=tuple(primitive.lines),
        alt=primitive.alt,
        src=primitive.src,
        credit=primitive.credit,
        picture_digest=primitive.picture_digest,
        picture_placeholder=primitive.picture_placeholder,
        play=primitive.play,
        badge=primitive.badge,
        picture_item_id=primitive.picture_item_id,
        picture_scale=primitive.picture_scale,
        item_id=primitive.item_id,
        open_item_id=primitive.open_item_id,
    )


def parts_of(
    primitives: Sequence[Primitive], *, origin_x: int = 0, origin_y: int = 0
) -> tuple[Part, ...]:
    """A page procedure's page-space primitives, as parts in the content box."""
    return tuple(part_of(one, origin_x=origin_x, origin_y=origin_y) for one in primitives)


def items_of(
    primitives: Sequence[Primitive],
    *,
    group_id: str = "page",
    origin_x: int = 0,
    origin_y: int = 0,
    desk: str = "",
) -> tuple[Item, ...]:
    """The same primitives as one unbreakable item: a page a desk owns and the pour cannot split.

    The item's height is the deepest part it prints, so the section measures the page the way it
    measures every other block, and its parts keep the absolutely placed x the procedure chose.
    """
    parts = parts_of(primitives, origin_x=origin_x, origin_y=origin_y)
    if desk:
        # The page states whose it is on every part: a page the pour cannot link to a section
        # still knows its desk, and the pour gives it that desk's ground.
        parts = tuple(replace(one, group_id=f"{desk}:{one.group_id or 'page'}") for one in parts)
    if not parts:
        return ()
    depth = max(one.y_px + one.height_px for one in parts)
    return (Item(kind="block", height_px=depth, parts=parts, group_id=group_id, keep_with=0),)
