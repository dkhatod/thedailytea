"""Breathing-page offer and provenance predicates shared by the editor and flow."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import pairwise

from app.curated.contracts.editorial import DeskPlan, EditorialPlan, TextRun
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.pacing import DENSE_SECTION_ITEMS, is_commerce, rest_still_rank

from .longread import body_words


def _desk_counts(desk: DeskPlan) -> int:
    return len(desk.features) + len(desk.briefs) + len(desk.rows)


def _desk_booked(desk: DeskPlan) -> set[str]:
    return {*desk.features, *desk.briefs, *desk.rows}


def _desk_owned(desk: DeskPlan) -> set[str]:
    return {*desk.item_ids, *_desk_booked(desk)}


def _first_dense_pair(plan: EditorialPlan) -> tuple[DeskPlan, DeskPlan] | None:
    for left, right in pairwise(plan.desks):
        if _desk_counts(left) >= DENSE_SECTION_ITEMS and _desk_counts(right) >= DENSE_SECTION_ITEMS:
            return left, right
    return None


def _valid_rows_pair(desks: Sequence[DeskPlan], left: DeskPlan, right: DeskPlan) -> bool:
    left_id = left.desk_id
    right_id = right.desk_id
    if not left_id or not right_id or left_id == right_id:
        return False
    ids = [desk.desk_id for desk in desks]
    if ids.count(left_id) != 1 or ids.count(right_id) != 1:
        return False
    return ids.index(left_id) + 1 == ids.index(right_id)


def _desk_assignments(plan: EditorialPlan) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for desk in plan.desks:
        for item_id in _desk_owned(desk):
            found.setdefault(item_id, set()).add(desk.desk_id)
    return found


def _rows_eligible(
    plan: EditorialPlan, left: DeskPlan, right: DeskPlan, run: TextRun | None
) -> list[str]:
    if run is None:
        return []
    left_id = left.desk_id
    right_id = right.desk_id
    booked = _desk_booked(left) | _desk_booked(right)
    assigned = _desk_assignments(plan)
    ids: list[str] = []
    for item_id in run.ids:
        if item_id == plan.lead or item_id not in booked or item_id in ids:
            continue
        owners = assigned.get(item_id, set())
        if len(owners) == 1 and next(iter(owners)) in (left_id, right_id):
            ids.append(item_id)
    return ids


def _still_offers(
    ids: Sequence[str], facts: Mapping[str, ItemFacts]
) -> tuple[list[str], list[str]]:
    lawful: list[tuple[tuple[int, float, str], str]] = []
    blocked: list[tuple[tuple[int, float, str], str]] = []
    seen: set[str] = set()
    for item_id in ids:
        if item_id in seen:
            continue
        seen.add(item_id)
        item = facts.get(item_id)
        rank = rest_still_rank(item_id, item) if item is not None else None
        if rank is None or item is None:
            continue
        (blocked if is_commerce(item) else lawful).append((rank, item_id))
    lawful.sort(reverse=True)
    blocked.sort(reverse=True)
    return [item_id for _rank, item_id in lawful], [item_id for _rank, item_id in blocked]


def _head_offer(run: TextRun, facts: Mapping[str, ItemFacts]) -> tuple[str | None, str | None]:
    if len(run.ids) < 2:
        return None, None
    item_id = run.ids[1]
    item = facts.get(item_id)
    if item is None or not item.title.strip():
        return None, None
    return (None, item_id) if is_commerce(item) else (item_id, None)


def _run_sound(run: TextRun, facts: Mapping[str, ItemFacts]) -> bool:
    if len(run.ids) < 2 or len(set(run.ids)) != len(run.ids):
        return False
    if run.first != run.ids[0] or run.last != run.ids[-1] or run.articles != len(run.ids):
        return False
    if any(item_id not in facts for item_id in run.ids):
        return False
    return sum(body_words(facts[item_id]) for item_id in run.ids) == run.words
