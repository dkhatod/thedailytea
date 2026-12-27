"""The desks a paper places items on, memoised by the desk table and the reader's choices.

Split out of `editor/desks.py` (which sat at its recorded budget) so the ordering rule and its
bounded memo stay one small module; `desks.py` imports `open_desks` back.
"""

from __future__ import annotations

import weakref
from collections.abc import Collection, Mapping

from app.curated.contracts.style import Style

from .desks import DeskRecord

_OPEN: dict[
    tuple[object, ...],
    tuple[weakref.ReferenceType[Style], object, object, object, object, tuple[DeskRecord, ...]],
] = {}
_OPEN_MAX = 256


def _open_key(
    style: Style,
    rooms: Mapping[str, str] | None,
    hidden: Collection[str],
    order: Mapping[str, int] | None,
    reader_desks: Collection[DeskRecord],
) -> tuple[object, ...]:
    return (
        id(style),
        tuple(sorted((rooms or {}).items())),
        tuple(sorted(hidden)),
        tuple(sorted((order or {}).items())),
        tuple(
            (row.id, row.name, row.parent, row.position, row.format, row.hidden)
            for row in reader_desks
        ),
    )


def open_desks(
    style: Style,
    rooms: Mapping[str, str] | None = None,
    *,
    hidden: Collection[str] = (),
    order: Mapping[str, int] | None = None,
    reader_desks: Collection[DeskRecord] = (),
) -> tuple[DeskRecord, ...]:
    """The desks this paper places items on, in print order.

    A desk the style marks `hidden` is opt-in: the paper leaves it out until the reader states
    a room for it (design §13, ruling D131). The reader's rooms are `Edition.desk_rooms`, the
    place a reader's per-desk choice lives (ADR-0100). A desk the *reader* hides is left out
    whatever the style says; the fallback desk is always open: it is where the rest goes
    (ADR-0138). `order` moves a desk to the reader's position; desks it does not name keep the
    style's order after those it does, among siblings. A parent precedes its children.
    """
    key = _open_key(style, rooms, hidden, order, reader_desks)
    hit = _OPEN.get(key)
    rooms_key = key[1]
    hidden_key = key[2]
    order_key = key[3]
    reader_key = key[4]
    if (
        hit is not None
        and hit[0]() is style
        and hit[1] == rooms_key
        and hit[2] == hidden_key
        and hit[3] == order_key
        and hit[4] == reader_key
    ):
        return hit[5]
    stated = rooms or {}
    placed = order or {}
    kept = [
        row
        for row in style.desks
        if row.fallback or (row.id not in hidden and (not row.hidden or row.id in stated))
    ]
    kept.extend(row for row in reader_desks if row.id not in hidden)
    by_id = {row.id: row for row in kept}
    siblings: dict[str | None, list[DeskRecord]] = {}
    for row in kept:
        parent = row.parent if row.parent in by_id and row.parent != row.id else None
        siblings.setdefault(parent, []).append(row)
    for group in siblings.values():
        group.sort(
            key=lambda row: ((0, placed[row.id]) if row.id in placed else (1, row.position), row.id)
        )
    result: list[DeskRecord] = []
    seen: set[str] = set()

    def append_tree(row: DeskRecord) -> None:
        if row.id in seen:
            return
        seen.add(row.id)
        result.append(row)
        for child in siblings.get(row.id, []):
            append_tree(child)

    for root in siblings.get(None, []):
        append_tree(root)
    # Do not drop a malformed cycle; the style validator can report it independently.
    for row in kept:
        append_tree(row)
    out = tuple(result)
    if len(_OPEN) >= _OPEN_MAX:
        _OPEN.clear()
    _OPEN[key] = (weakref.ref(style), rooms_key, hidden_key, order_key, reader_key, out)
    return out
