"""Membership and rundown bookkeeping for the page pour."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .columns import Item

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
