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


def _outranks(
    first: tuple[DeskRecord, FormPredicate], second: tuple[DeskRecord, FormPredicate]
) -> bool:
    """Whether the first claim would have beaten the second on the ladder."""

    def key(one: tuple[DeskRecord, FormPredicate]) -> tuple[int, int, int]:
        row, predicate = one
        return (_specificity(predicate, row), -row.priority, row.position)

    return key(first) < key(second)


def _hidden_placement(desk: str, into: str) -> Reason:
    """The structured reason a reader-hidden desk sends a story to the residual desk (More)."""
    return Reason(kind="desk", code="desk.hidden", params={"desk": desk, "into": into})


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

    A stated desk that is open wins first; a stated desk the reader hid goes to the residual
    desk. A stale or never-opened stated desk claims nothing. Otherwise claims are compared
    before visibility: a hidden winning claim is placed strictly on the residual desk (More),
    never on the next open claim, while a hidden losing claim leaves the open winner eligible.
    """
    rows = open_desks(style, rooms, hidden=hidden, order=order)
    ids = tuple(row.id for row in rows)
    residual = next(row for row in style.desks if row.fallback)
    refused_rows = tuple(row for row in style.desks if row.id in hidden and not row.fallback)
    refused_ids = {row.id for row in refused_rows}
    stated = source_desks.get(item.source_id)

    if stated is not None:
        if stated in ids:
            return stated, Reason(kind="desk", code="desk.stated", params={"desk": stated})
        if stated in refused_ids:
            return residual.id, _hidden_placement(stated, residual.id)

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
    refused = claims(refused_rows)
    if refused is not None and (won is None or _outranks(refused, won)):
        return residual.id, _hidden_placement(refused[0].id, residual.id)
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

    params: dict[str, str] = {"kind": item.kind, "desk": residual.id}
    if stated is not None:
        params["stated"] = stated
    return residual.id, Reason(kind="desk", code="desk.fallback", params=params)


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


from .desks_open import open_desks as open_desks  # noqa: E402 - re-export
