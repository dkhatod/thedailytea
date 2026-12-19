"""The back page's held candidates: what the paper did not print, and in what rank."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.editorial import ALSO_PRINT_LIMIT, EditorialPlan, Ledger, LedgerNumber


@dataclass(frozen=True)
class Held:
    """One candidate: the reason it is owed and where it stands in the plan's order."""

    item_id: str
    desk_id: str
    rank: int
    why: str


def committed(plan: EditorialPlan) -> list[str]:
    """The story members the edition placed under a principal: they print once, so More
    holds them before the optional remainder the ledger offers."""
    return [
        line.item_id
        for feature in plan.features
        for line in (feature.also or ())[:ALSO_PRINT_LIMIT]
    ]


def held(
    ledger: Ledger,
    spilled: Mapping[str, LedgerNumber],
    printed: frozenset[str] | set[str],
    desk_of: Mapping[str, str],
    pool: Sequence[str],
    *,
    committed: Sequence[str] = (),
) -> list[Held]:
    """Every plan item the composed paper did not print, in the plan's own reading order."""
    owed: dict[str, Held] = {}
    # A story member the edition commits to (its principal's ALSO line is its one place) is
    # held first: an optional capped remainder must never take its row on the back page.
    for item_id in committed:
        if item_id in printed or item_id in owed:
            continue
        owed[item_id] = Held(item_id, desk_of.get(item_id, ""), len(owed), "held_by_fitter")
    # The ledger's own `item_ids` are the desk's ranked order (best first): that is the
    # strength the editor already stated, so it is the rank the back chooses by.
    for desk_id, numbers in desk_groups(ledger, spilled).items():
        for number in numbers:
            why = "capped_by_front" if number.key.endswith(".spilled") else "spilled_by_desk"
            for item_id in number.item_ids:
                if item_id in printed or item_id in owed:
                    continue
                owed[item_id] = Held(item_id, desk_of.get(item_id, desk_id), len(owed), why)
    # A fitter can hold a plan item without any ledger count. It is still owed a row, after
    # everything the counts state, in the plan's own reading order.
    for item_id in pool:
        if item_id in printed or item_id in owed:
            continue
        owed[item_id] = Held(item_id, desk_of.get(item_id, ""), len(owed), "held_by_fitter")
    return sorted(owed.values(), key=lambda candidate: candidate.rank)


def desk_groups(
    ledger: Ledger, spilled: Mapping[str, LedgerNumber]
) -> dict[str, list[LedgerNumber]]:
    """The desk counts that point here, capped fronts first, in ledger key order."""
    out: dict[str, list[LedgerNumber]] = {}
    numbers = {**ledger.numbers, **spilled}
    for key in sorted(numbers):
        number = numbers[key]
        if not key.startswith("desk.") or number.destination != "More" or not number.item_ids:
            continue
        desk_id = key.split(".", 2)[1]
        out.setdefault(desk_id, []).append(number)
    return out
