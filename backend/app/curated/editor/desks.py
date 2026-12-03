"""One claim resolver over the paper's style records (ADR-0100 §2).

The style owns the rows and their predicates; this module owns the order in which
they are tried and the one structured reason each decision emits. There is no
kind ladder and no document read at import: a second section is a style row.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import DeskRecord
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import FormPredicate, passes_predicate, resolve_fact
from app.curated.contracts.style import Style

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
_RUNG_ORDER = {"facts.outlet": 1, "facts.topics": 2, "facts.shape": 3}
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


def open_desks(style: Style, rooms: Mapping[str, str] | None = None) -> tuple[DeskRecord, ...]:
    """The desks this paper places items on, in print order.

    A desk the style marks `hidden` is opt-in: the paper leaves it out until the reader states
    a room for it (design §13, ruling D131). The reader's rooms are `Edition.desk_rooms`, the
    one place a reader's per-desk choice lives (ADR-0100); a desk with no row is never hidden
    and needs no room. The fallback desk is always open: it is where the rest goes.
    """
    stated = rooms or {}
    return tuple(
        sorted(
            (row for row in style.desks if row.fallback or not row.hidden or row.id in stated),
            key=lambda row: (row.position, row.id),
        )
    )


def desk_for(
    item: ItemFacts,
    source_desks: Mapping[str, str | None],
    cut_rule: CutRule,
    style: Style,
    *,
    rooms: Mapping[str, str] | None = None,
) -> tuple[str, Reason]:
    """Return the item's desk and the one rule that chose it.

    `rooms` is the reader's stated choice per desk: the only way a `hidden` (opt-in) desk is
    tried at all, so an unasked desk claims nothing and its items fall to an open desk.
    """
    rows = open_desks(style, rooms)
    ids = tuple(row.id for row in rows)
    stated = source_desks.get(item.source_id)

    if stated is not None and stated in ids:
        return stated, Reason(kind="desk", code="desk.stated", params={"desk": stated})

    # Every claim that matches, then the most specific rule wins: ADR-0100 §2's ladder, read off
    # the facts each row states instead of a number the row happens to carry.
    candidates: list[tuple[int, int, int, DeskRecord, FormPredicate]] = []
    for row in rows:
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
    if candidates:
        _rank, _priority, _position, row, matched = min(
            candidates, key=lambda one: (one[0], one[1], one[2])
        )
        if stated is not None and stated not in ids:
            return row.id, Reason(
                kind="desk",
                code="desk.fallback",
                params={"stated": stated, "desk": row.id},
            )
        return row.id, row.claim_reason(row.id, item.kind, rung=rung_code(matched, row))

    fallback = next(row for row in style.desks if row.fallback)
    params: dict[str, str] = {"kind": item.kind, "desk": fallback.id}
    if stated is not None:
        params["stated"] = stated
    # The fallback states its own rung: it claims everything no other rule asked for.
    return fallback.id, Reason(kind="desk", code="desk.fallback", params=params)
