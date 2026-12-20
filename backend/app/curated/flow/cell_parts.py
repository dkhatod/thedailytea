"""One cell's rendered parts: its block context, page moves and already-drawn check."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_parts import BlockContext, Part, Slots
from .measure.block_layout import render
from .column_items import src_key


def render_block(
    style: Style,
    cuts: Mapping[str, Cut],
    block: str,
    values: Slots,
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
    rows: Sequence[str] = (),
) -> list[Part] | None:
    """One block's parts at `width`, or None when the style has no such block."""
    if block not in style.blocks:
        return None
    parts = render(
        style,
        block,
        _context(values, item, type_scale, rows),
        width,
        cuts,
    )
    return parts or None


def _context(
    values: Slots,
    item: ItemFacts,
    type_scale: TypeScale | None,
    rows: Sequence[str] = (),
) -> BlockContext:
    """A block's render context: the words, the item, the list it prints, the type factors."""
    return BlockContext(
        values=dict(values), item=item, type_scale=type_scale or TypeScale(), rows=tuple(rows)
    )


def already_on_a_page(drawn: set[str], item: ItemFacts) -> bool:
    """Whether the item's still is already printed somewhere in the edition."""
    picture = item.picture
    return picture is not None and bool(picture.url) and src_key(picture.url) in drawn


def shift(parts: Sequence[Part], dy: int) -> list[Part]:
    """The same parts, moved down the page; each keeps the item and group it names."""
    return [replace(part, y_px=part.y_px + dy) for part in parts]
