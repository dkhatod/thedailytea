"""One claim resolver over the paper's style records (ADR-0100 §2).

The style owns the rows and their predicates; this module owns the order in which
they are tried and the one structured reason each decision emits. There is no
kind ladder and no document read at import: a second section is a style row.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping

from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import DeskRecord
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import FormPredicate, passes_predicate, resolve_fact
from app.curated.contracts.style import Style
from app.curated.editor.types import EditError

#: The rung a claim predicate states, by the fact it reads (ADR-0100 §2). One table, so a row that
#: adds a claim adds no code: the reason names the rule that fired, never the row that holds it.
_RUNG_BY_PATH = {
    "facts.kind": "desk.kind",
    "facts.shape": "desk.shape",
    "facts.topics": "desk.topic",
}

#: How specific a **matched claim** is, lower first (ADR-0100 §2's ladder). The specificity of the
#: rule that fired decides, not of the row that holds it: a section claiming a kind and an outlet
#: asks for a lot with the outlet and for almost nothing with the kind, so the item's claim decides
#: which of the two it made. `priority` then separates two sections asking the same thing, and
#: `position` separates the rest, so the ladder is stable and a designer can still move a desk.
_RUNG_ORDER = {"facts.source_plugin": 0, "facts.outlet": 1, "facts.topics": 2, "facts.shape": 3}
_OTHER_RUNG = 2  # a bundle, a series, a coverage: the reader's word about a source
_KIND_RUNG = 5
_LENGTH_RUNG = 4


def _specificity(predicate: FormPredicate, row: DeskRecord) -> int:
    """The ladder step a matched claim sits on, most specific first."""
    if row.length_min_minutes is not None:
        return _LENGTH_RUNG
    if predicate.path == "facts.kind":
        return _KIND_RUNG
    return _RUNG_ORDER.get(predicate.path, _OTHER_RUNG)


def rung_code(predicate: FormPredicate, row: DeskRecord) -> str:
    """The ladder step a matched claim belongs to, with the length floor above every path."""
    if row.length_min_minutes is not None:
        return "desk.length"
    return _RUNG_BY_PATH.get(predicate.path, "desk.claim")


def stated_rooms(source_desks: Mapping[str, str | None]) -> dict[str, str]:
    """The rooms a reader opens by naming a desk for a source: one `usual` room per stated desk.

    Naming a desk for a source is asking for that room, so an opt-in desk opens for it. Without
    this a reader's explicit Section choice for a source was ignored (`desk.fallback`).
    """
    return {desk: "usual" for desk in source_desks.values() if desk}


_OPEN: dict[tuple[object, ...], tuple[object, object, object, object, tuple[DeskRecord, ...]]] = {}
_OPEN_MAX = 256


def _open_key(
    style: Style,
    rooms: Mapping[str, str] | None,
    hidden: Collection[str],
    order: Mapping[str, int] | None,
) -> tuple[object, ...]:
    return (
        id(style),
        tuple(sorted((rooms or {}).items())),
        tuple(sorted(hidden)),
        tuple(sorted((order or {}).items())),
    )


def open_desks(
    style: Style,
    rooms: Mapping[str, str] | None = None,
    *,
    hidden: Collection[str] = (),
    order: Mapping[str, int] | None = None,
) -> tuple[DeskRecord, ...]:
    """The desks this paper places items on, in print order.

    A desk the style marks `hidden` is opt-in: the paper leaves it out until the reader states
    a room for it (design §13, ruling D131). The reader's rooms are `Edition.desk_rooms`, the
    place a reader's per-desk choice lives (ADR-0100). A desk the *reader* hides is left out
    whatever the style says; the fallback desk is always open: it is where the rest goes
    (ADR-0138). `order` moves a desk to the reader's position; desks it does not name keep the
    style's order after those it does, among siblings. A parent precedes its children.
    """
    key = _open_key(style, rooms, hidden, order)
    hit = _OPEN.get(key)
    rooms_key = key[1]
    hidden_key = key[2]
    order_key = key[3]
    if (
        hit is not None
        and hit[0]() is style  # type: ignore[operator]
        and hit[1] == rooms_key
        and hit[2] == hidden_key
        and hit[3] == order_key
    ):
        return hit[4]
    stated = rooms or {}
    placed = order or {}
    kept = [
        row
        for row in style.desks
        if row.fallback or (row.id not in hidden and (not row.hidden or row.id in stated))
    ]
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
    import weakref

    _OPEN[key] = (weakref.ref(style), rooms_key, hidden_key, order_key, out)
    return out


def _outranks(
    first: tuple[DeskRecord, FormPredicate], second: tuple[DeskRecord, FormPredicate]
) -> bool:
    """Whether the first claim would have beaten the second on the ladder."""

    def key(one: tuple[DeskRecord, FormPredicate]) -> tuple[int, int, int]:
        row, predicate = one
        return (_specificity(predicate, row), -row.priority, row.position)

    return key(first) < key(second)


def desk_for(
    item: ItemFacts,
    source_desks: Mapping[str, str | None],
    cut_rule: CutRule,
    style: Style,
    *,
    rooms: Mapping[str, str] | None = None,
    hidden: Collection[str] = (),
    order: Mapping[str, int] | None = None,
) -> tuple[str, Reason]:
    """Return the item's desk and the one rule that chose it.

    `rooms` is the reader's stated choice per desk: the only way a `hidden` (opt-in) desk is
    tried at all, so an unasked desk claims nothing and its items fall to an open desk.
    """
    rows = open_desks(style, rooms, hidden=hidden, order=order)
    ids = tuple(row.id for row in rows)
    stated = source_desks.get(item.source_id)

    if stated is not None and stated in ids:
        return stated, Reason(kind="desk", code="desk.stated", params={"desk": stated})

    def claims(
        among: tuple[DeskRecord, ...],
    ) -> tuple[DeskRecord, FormPredicate] | None:
        """The most specific claim among these desks: ADR-0100 §2's ladder, read off the facts."""
        candidates: list[tuple[int, int, int, DeskRecord, FormPredicate]] = []
        for row in among:
            if row.fallback:
                continue
            if row.length_min_minutes is not None:
                floor = row.length_min_minutes or cut_rule.medium_max_minutes + 1
                if item.length is None or item.length.value < floor:
                    continue
            for predicate in row.claim:
                if passes_predicate(predicate, resolve_fact(predicate.path, [item], ())):
                    candidates.append(
                        (_specificity(predicate, row), -row.priority, row.position, row, predicate)
                    )
                    break
        if not candidates:
            return None
        _rank, _priority, _position, row, matched = min(
            candidates, key=lambda one: (one[0], one[1], one[2])
        )
        return row, matched

    won = claims(rows)
    # A desk the reader hid would have claimed this story: it prints on the desk that claims it
    # next, and the reason names the desk the reader left out (ADR-0138 §5).
    refused = next(
        (
            one
            for one in (claims(tuple(r for r in style.desks if r.id in hidden and not r.fallback)),)
            if one is not None
        ),
        None,
    )
    if refused is not None and (won is None or _outranks(refused, won)):
        row = won[0] if won is not None else next(r for r in style.desks if r.fallback)
        return row.id, Reason(
            kind="desk",
            code="desk.hidden",
            params={"desk": refused[0].id, "into": row.id},
        )
    if won is not None:
        row, matched = won
        if stated is not None and stated not in ids:
            return row.id, Reason(
                kind="desk",
                code="desk.fallback",
                params={"stated": stated, "desk": row.id},
            )
        extra = {"claim_path": matched.path} if matched.path == "facts.source_plugin" else {}
        return row.id, row.claim_reason(row.id, item.kind, rung=rung_code(matched, row), **extra)

    fallback = next(row for row in style.desks if row.fallback)
    params: dict[str, str] = {"kind": item.kind, "desk": fallback.id}
    if stated is not None:
        params["stated"] = stated
    # The fallback states its own rung: it claims everything no other rule asked for.
    return fallback.id, Reason(kind="desk", code="desk.fallback", params=params)


def desk_items(
    pool: Iterable[ItemFacts],
    *,
    desk: str,
    source_desks: Mapping[str, str | None],
    cut_rule: CutRule | None,
    style: Style | None,
    rooms: Mapping[str, str],
    hidden: Collection[str],
    order: Mapping[str, int],
) -> frozenset[str]:
    """The pool items one desk owns, so the desk's fullest view can drop their history.

    The desk of an item is `editor.desks.desk_for`'s answer — the one rule that claims an item
    — so the preview and the paper never disagree about whose story it is. Without the style's
    section records there is no claim to read, and an engine fault is the honest answer: a
    fullest view that quietly printed today's paper would be worse than a refusal.
    """
    if style is None or cut_rule is None:
        raise EditError("a desk's fullest view needs the style's section records")
    return frozenset(
        item.item_id
        for item in pool
        if desk_for(item, source_desks, cut_rule, style, rooms=rooms, hidden=hidden, order=order)[0]
        == desk
    )
