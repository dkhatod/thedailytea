"""A page procedure's primitives as the parts a section carries (the one adapter).

`flow/wall.py` and `flow/feature_page.py` draw a page: their output is the page plan's own
`Primitive`, because that is what the reader draws. A desk, though, is built as **sections**, and
a section carries the block renderer's `Part`/`Item` — two shapes of one thing. This module is
the single translation between them, so a new page procedure never has to learn the section
model, and no section learns a procedure's vocabulary.

One responsibility: `parts_of(primitives)` and `items_of(primitives, …)`. The parts keep the
positions the procedure measured; the item states the page it belongs on.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.page_plan import Primitive

from .blocks import Part
from .columns import Item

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


def part_of(primitive: Primitive) -> Part:
    """One page primitive as the part a block renderer would have measured."""
    return Part(
        type="picture"
        if primitive.type == "picture"
        else ("rule" if primitive.type == "rule" else "text"),
        role=_ROLE.get(primitive.role, "body"),  # type: ignore[arg-type]
        tone=primitive.tone,
        cut=primitive.cut or "",
        size_px=primitive.size_px or 0,
        line_px=primitive.line_px or 0,
        w_px=primitive.w_px,
        height_px=primitive.h_px,
        caps=primitive.caps,
        tracking_px=primitive.tracking_px,
        group_id=primitive.group_id,
        x_px=primitive.x_px,
        y_px=primitive.y_px,
        lines=tuple(primitive.lines),
        alt=primitive.alt,
        src=primitive.src,
        play=primitive.play,
        badge=primitive.badge,
        picture_item_id=primitive.picture_item_id,
        picture_scale=primitive.picture_scale,
        item_id=primitive.item_id,
    )


def parts_of(primitives: Sequence[Primitive]) -> tuple[Part, ...]:
    """A page procedure's primitives, as the parts one section can carry."""
    return tuple(part_of(one) for one in primitives)


def items_of(primitives: Sequence[Primitive], *, group_id: str = "page") -> tuple[Item, ...]:
    """The same primitives as one unbreakable item: a page a desk owns and the pour cannot split.

    The item's height is the deepest part it prints, so the section measures the page the way it
    measures every other block, and its parts keep the absolutely placed x the procedure chose.
    """
    parts = parts_of(primitives)
    if not parts:
        return ()
    depth = max(one.y_px + one.height_px for one in parts)
    return (Item(kind="block", height_px=depth, parts=parts, group_id=group_id, keep_with=0),)
