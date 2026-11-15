"""Writing a page: the measured parts an item holds, as the primitives the reader draws.

A column is a run of items; an item is a run of parts. This module is the one place the two
are turned into the page plan's primitives, at the coordinates the pour gave them, with the
tone, the cut and the group the plan names them by (interface item 5).
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame

from .blocks import Part
from .columns import Item


def column_primitives(
    placed: Sequence[Item], x_px: int, top_px: int, w_px: int
) -> tuple[list[Primitive], int]:
    """One column's primitives, and the deepest y they reach.

    Consecutive lines of one paragraph become one primitive: a run of lines is the unit
    that stacks at `y_px + i * line_px` (interface item 5). An item with parts (a heading,
    a quote, a card) writes one primitive per part, at the offsets its glue and heights set.
    """
    primitives: list[Primitive] = []
    y = top_px
    run: list[Item] = []
    for item in (*placed, None):
        if item is not None and item.kind == "line":
            run.append(item)
            continue
        if run:
            primitives.append(_text_primitive(run, x_px, y, w_px))
            y += sum(one.height_px for one in run)
            run = []
        if item is None:
            break
        if item.kind == "gap":
            y += item.height_px
            continue
        for primitive in _item_primitives(item, x_px, y, w_px):
            primitives.append(primitive)
        y += item.height_px
    return primitives, y


def _item_primitives(item: Item, x_px: int, y_px: int, w_px: int) -> list[Primitive]:
    """An unbreakable item's parts as primitives, stacked at their own glues."""
    out: list[Primitive] = []
    y = y_px
    for number, part in enumerate(item.parts):
        y += part.glue_px
        primitive = _part_primitive(part, item, x_px, y, w_px)
        if number == 0:
            # The block is named once, on the part that starts it (contract, `BlockRef`).
            primitive = primitive.model_copy(
                update={"block_index": item.block_index, "line_index": item.first_line}
            )
        out.append(primitive)
        y += part.height_px
    return out


def _part_primitive(part: Part, item: Item | _NoItem, x_px: int, y_px: int, w_px: int) -> Primitive:
    """One measured part as the primitive the reader draws."""
    common = {
        "x_px": x_px,
        "y_px": y_px,
        "w_px": part.w_px or w_px,
        "h_px": part.height_px,
        "tone": part.tone,
        "item_id": item.item_id,
        "group_id": item.group_id,
        "note_n": item.note_n,
    }
    if part.type == "picture":
        return Primitive(type="picture", role="picture", alt=part.alt, **common)
    if part.type == "rule":
        return Primitive(type="rule", role="rule", **common)
    if part.type == "marks":
        return Primitive(type="marks", role="marks", **common)
    if part.type == "rows":
        return Primitive(
            type="rows",
            role="row",
            cut=part.cut,
            size_px=part.size_px,
            line_px=part.line_px,
            lines=list(part.lines),
            **common,
        )
    return Primitive(
        type="text",
        role=part.role,
        cut=part.cut,
        size_px=part.size_px,
        line_px=part.line_px,
        lines=list(part.lines),
        **common,
    )


def _text_primitive(items: Sequence[Item], x_px: int, y_px: int, w_px: int) -> Primitive:
    """One text primitive: the lines of one paragraph run, in this column."""
    first = items[0]
    return Primitive(
        type="text",
        x_px=x_px,
        y_px=y_px,
        w_px=w_px,
        h_px=sum(item.height_px for item in items),
        role=first.role,
        tone=first.tone,
        cut=first.cut,
        size_px=first.size_px,
        line_px=first.line_px,
        lines=[line for item in items for line in item.lines],
        block_index=first.block_index,
        line_index=first.first_line,
        item_id=first.item_id,
        group_id=first.group_id,
    )


def head_primitives(head: Sequence[Part], frame: Frame, top: int) -> list[Primitive]:
    """The head's parts, stacked at the content's left edge, each at its own glue."""
    primitives: list[Primitive] = []
    y = top
    for part in head:
        y += part.glue_px
        primitives.append(_part_primitive(part, _NO_ITEM, frame.margin_left_px, y, part.w_px))
        y += part.height_px
    return primitives


class _NoItem:
    """A head part belongs to no column item: it names no block and no note."""

    item_id = None
    group_id = None
    note_n = None


_NO_ITEM = _NoItem()
