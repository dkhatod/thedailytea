"""Membership and rundown bookkeeping for the page pour."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.page_plan import BlockRef, Primitive

from ..columns import Item

#: The block groups whose items print a feature's stream (page kit §5, §7.4). A preview's
#: tail states its time on the page, so it claims the feature even when its card did not fit.
STREAM_GROUPS = ("body", "preview", "notice", "tail")


def _feature_printed(item: Item) -> str | None:
    """The feature whose stream printed this item, which is what a page counts (`feat(x.f)`).

    A body, preview or notice item is its own feature. A pairing line belongs to the feature
    it follows, so it counts that feature and never the paired item: a paired item is in the
    pairing group, and the edition's features must not outnumber the features it prints.
    An ALSO line counts its principal, not the member whose words it sets. A note, a rundown
    row and a gap count no feature.
    """
    if item.item_id is None or item.note_n is not None:
        return None
    key, _, owner = (item.group_id or "").partition(":")
    if key in STREAM_GROUPS:
        return item.item_id
    if key in ("pairing", "also"):
        return owner or None
    return None


def _rundown_row_id(item: Item) -> str | None:
    """A rundown row's id, if the item is one: a group's head carries no id, its rows do."""
    if not (item.group_id or "").startswith("rundown:"):
        return None
    return item.item_id


def _rows_left(pool: Mapping[str, Sequence[Item]]) -> int:
    """How many rundown rows are still to print, which is the number the section's head shows."""
    return sum(len(rows) for rows in pool.values())


def own_end(items: Sequence[Item], start: int, owner: str) -> int:
    """Where the run of items that belong to the page's own piece ends (§13).

    A page that prints a body's lines belongs to that piece, so the next item of another
    piece (a pairing line, a member's row, another story's card) does not print there: the
    run ends where that item begins and the page closes. Notes and gaps carry no item id
    and are the piece's own furniture, so they travel with it.

    The page is owned by what it has already printed (`owner`) or by the body its stream
    opens with: a page that starts with a body's first line is that body's page before a
    primitive is written. A page that opens with another piece's block is not owned by a
    body, and keeps the older rule.
    """
    owner = owner or _opening_owner(items, start)
    if not owner:
        return len(items)
    end = start
    while end < len(items) and items[end].item_id in (None, owner):
        end += 1
    return end


def _opening_owner(items: Sequence[Item], start: int) -> str:
    """The story whose card or body opens the stream, otherwise no owner."""
    if start >= len(items):
        return ""
    group = items[start].group_id or ""
    if group != "card" and not group.startswith("body:"):
        return ""
    return items[start].item_id or ""


def _blocks_on(primitives: Sequence[Primitive], item_id: str) -> list[BlockRef]:
    """The block groups this page prints, each with its part of the whole (contract §2.2)."""
    return [
        BlockRef(
            group_id=primitive.group_id or f"{item_id}:{primitive.block_index}",
            item_id=item_id,
            part=1,
            of_parts=1,
        )
        for primitive in primitives
        if primitive.block_index is not None and primitive.line_index == 0
    ]
