"""What the three furniture pages share: rendering a block, stacking, and writing a page.

A furniture page is a whole page, not a column: its blocks are rendered at the frame's own
width, stacked at their measured heights, and written at the frame's content edge. The
writing is `write.parts_primitives`, so a page and a column cannot disagree about where a
block's parts go (`blocks._place` measured them; no one re-derives them).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from ..block_layout import height_of
from ..block_layout import render as render_block
from ..blocks import BlockContext, Part
from ..keyed import Keyed
from ..write import parts_primitives
from .covers import has_contents


def render(
    style: Style,
    block: str,
    values: Mapping[str, str | Keyed],
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    item: ItemFacts | None = None,
    rows: Sequence[str | Keyed] = (),
    opened: bool = False,
    type_scale: TypeScale | None = None,
) -> list[Part]:
    """One furniture block, measured at the width the page gives it.

    `type_scale` is the frame's own (§12): a furniture page sets the paper's type like any
    other page, so a phone cover's masthead and a phone contents row follow the same factors.
    """
    ctx = BlockContext(
        values=dict(values),
        item=item,
        rows=tuple(rows),
        open=opened,
        type_scale=type_scale or TypeScale(),
    )
    return render_block(style, block, ctx, w_px, cuts)


def stack(blocks: Sequence[Sequence[Part]]) -> list[Part]:
    """The blocks one under another, each starting where the one before it ended."""
    out: list[Part] = []
    y = 0
    for block in blocks:
        out.extend(replace(part, y_px=part.y_px + y) for part in block)
        y += height_of(block)
    return out


def side_by_side(
    left: Sequence[Part], right: Sequence[Part], width_px: int, gutter_px: int
) -> list[Part]:
    """Two rendered columns as one run: level at the top, each at its own half's width."""
    # Each part already carries the width its own block measured. Widening the left parts
    # to the column would give a 41 px label a 306 px box over the value beside it.
    return [
        *left,
        *(replace(part, x_px=part.x_px + width_px + gutter_px) for part in right),
    ]


def own(parts: Sequence[Part], item_id: str | None, group_id: str | None) -> list[Owner]:
    """Name every part of one block: the item it prints, and the group the plan knows it by."""
    return [(item_id, group_id)] * len(parts)


def written(
    parts: Sequence[Part],
    frame: Frame,
    *,
    owners: Sequence[Owner] | None = None,
    top_px: int | None = None,
) -> tuple[list[Primitive], int]:
    """A page's parts as primitives at the frame's content edge, and the deepest y.

    `owners` names what each part prints, so a cover's list line and a contents row carry
    the item they name (`item_id`) and the plan's group (`cover:list`, `contents:list`).
    """
    primitives, depth = parts_primitives(
        parts,
        frame.margin_left_px,
        frame.margin_top_px if top_px is None else top_px,
        frame.content_px,
    )
    if owners is not None:
        primitives = [
            primitive.model_copy(update={"item_id": item_id, "group_id": group_id})
            for primitive, (item_id, group_id) in zip(primitives, owners, strict=True)
        ]
    return primitives, depth


def room(frame: Frame) -> int:
    """The height a page's content may use."""
    return frame.height_px - frame.margin_top_px - frame.margin_bottom_px


#: Who a part prints: the item it names, and the group the plan knows it by.
Owner = tuple[str | None, str | None]


def blank(parts: Sequence[Part]) -> list[Owner]:
    """No item and no group: a part the plan names by its block only."""
    return [(None, None)] * len(parts)


def other_features(style: Style, plan: EditorialPlan) -> list[str]:
    """The lead is never in the cover's list; a contents page caps it at `COVER_LINES` (§5).

    The cap follows the rule that prints the contents page, never a second copy of it: a day
    whose front matter has no contents page has the cover as its only feature list, so it
    lists every feature it holds.
    """
    others = [feature.item_id for feature in plan.features if feature.item_id != plan.lead]
    if has_contents(style, plan):
        return others[:COVER_LINES]
    return others


#: The feature lines a cover lists when the edition also prints a contents page (§5).
COVER_LINES = 4


def unsaid(body: Sequence[Part], words: Mapping[str, str | Keyed]) -> Mapping[str, str | Keyed]:
    """The end line's words, with the statement left out when the layout block said it.

    A cover's layout block may print the edition's statement, and the end line printed it
    again under it (DK0392's round-4 shot). One fact, one place: the check reads the words
    the body actually printed, so a layout that says the statement keeps it and a layout
    that does not still gets it from the end line.
    """
    said = " ".join(line.text for part in body for line in part.lines)
    statement = str(words.get("edition.statement", ""))
    if statement and statement in said:
        return {**words, "edition.statement": ""}
    return words
