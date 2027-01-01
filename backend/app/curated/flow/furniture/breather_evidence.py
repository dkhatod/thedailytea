"""Breathing-page evidence, permission and seam predicates."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan, TextRun
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import BACK_MATTER_SECTIONS, WordAtom, printed_atom_words
from app.curated.contracts.pacing import is_commerce, rest_still_rank
from app.curated.contracts.title_key import title_key

from ..exhibit import src_key
from ..section_types import Built, Section, Sections


def _reason(code: str, params: Mapping[str, JsonScalar]) -> Reason:
    return Reason(kind="art", code=code, params=dict(params))


def _param_text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _param_uint(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _refusal(
    state: Built,
    sections: Sequence[Section],
    why: str,
    *,
    because: str = "",
    slot: str = "",
    **observed: JsonScalar,
) -> Sections:
    params: dict[str, JsonScalar] = {
        "why": why,
        "frame": state.frame_id,
        "because": because,
        "slot": slot,
    }
    params.update(observed)
    return Sections(list(sections), [_reason("art.breathing_page_refused", params)])


def _desk_counts(desk: DeskPlan) -> int:
    return len(desk.features) + len(desk.briefs) + len(desk.rows)


def _desk_booked(desk: DeskPlan) -> set[str]:
    return {*desk.features, *desk.briefs, *desk.rows}


def _desk_owned(desk: DeskPlan) -> set[str]:
    return {*desk.item_ids, *_desk_booked(desk)}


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
    booked = _desk_booked(left) | _desk_booked(right)
    assigned = _desk_assignments(plan)
    ids: list[str] = []
    for item_id in run.ids:
        if item_id == plan.lead or item_id not in booked or item_id in ids:
            continue
        owners = assigned.get(item_id, set())
        if len(owners) == 1 and next(iter(owners)) in (left.desk_id, right.desk_id):
            ids.append(item_id)
    return ids


def _offers(ids: Sequence[str], facts: Mapping[str, ItemFacts]) -> tuple[list[str], list[str]]:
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


def _item_body_words(item: ItemFacts) -> int:
    return sum(
        block.words if block.words is not None else len(block.text.split()) for block in item.body
    )


def _run_sound(run: TextRun, facts: Mapping[str, ItemFacts]) -> bool:
    if len(run.ids) < 2 or len(set(run.ids)) != len(run.ids):
        return False
    if run.first != run.ids[0] or run.last != run.ids[-1] or run.articles != len(run.ids):
        return False
    if any(item_id not in facts for item_id in run.ids):
        return False
    return sum(_item_body_words(facts[item_id]) for item_id in run.ids) == run.words


def _section_primary_ids(section: Section) -> set[str]:
    if section.section_id in BACK_MATTER_SECTIONS:
        return set()
    found = {str(item_id) for item_id in section.features if item_id}
    for item in section.items:
        item_id = getattr(item, "item_id", None)
        if item_id:
            found.add(str(item_id))
        for part in getattr(item, "parts", ()):
            part_id = getattr(part, "item_id", None)
            if part_id:
                found.add(str(part_id))
    return found


def _primary_homes(sections: Sequence[Section]) -> dict[str, set[str | None]]:
    homes: dict[str, set[str | None]] = {}
    for section in sections:
        for item_id in _section_primary_ids(section):
            homes.setdefault(item_id, set()).add(section.desk_id)
    return homes


def _rows_seam(
    sections: Sequence[Section],
    plan: EditorialPlan,
    left: DeskPlan,
    right: DeskPlan,
    left_span: tuple[int, int],
    right_span: tuple[int, int],
) -> tuple[set[str], set[str], list[str], bool]:
    assigned = _desk_assignments(plan)
    homes = _primary_homes(sections)
    own: list[set[str]] = []
    clean = True
    for desk_id, span in ((left.desk_id, left_span), (right.desk_id, right_span)):
        start, end = span
        found: set[str] = set()
        for section in sections[start : end + 1]:
            for item_id in _section_primary_ids(section):
                if assigned.get(item_id) != {desk_id}:
                    clean = False
                    continue
                found.add(item_id)
                if homes.get(item_id) != {desk_id}:
                    clean = False
        own.append(found)
    left_ids, right_ids = own
    eligible = [
        item_id
        for item_id in _rows_eligible(plan, left, right, plan.text_run)
        if (assigned.get(item_id) == {left.desk_id} and item_id in left_ids)
        or (assigned.get(item_id) == {right.desk_id} and item_id in right_ids)
    ]
    return left_ids, right_ids, eligible, clean


def _desk_span(sections: Sequence[Section], desk_id: str) -> tuple[int, int] | None:
    found = [index for index, section in enumerate(sections) if section.desk_id == desk_id]
    if not found:
        return None
    if found != list(range(found[0], found[-1] + 1)):
        return None
    return found[0], found[-1]


def _unprinted(ids: Sequence[str], facts: Mapping[str, ItemFacts], printed: set[str]) -> list[str]:
    kept: list[str] = []
    for item_id in ids:
        item = facts.get(item_id)
        picture = item.picture if item is not None else None
        url = picture.url if picture is not None else None
        if url and src_key(url) not in printed:
            kept.append(item_id)
    return kept


def _picture_keys(sections: Sequence[Section], drawn: set[str]) -> set[str]:
    used = {key for key in drawn if key}
    for section in sections:
        for part in section.head:
            src = getattr(part, "src", None)
            if getattr(part, "type", None) == "picture" and src:
                used.add(src_key(src))
        for item in section.items:
            for part in item.parts:
                src = getattr(part, "src", None)
                if getattr(part, "type", None) == "picture" and src:
                    used.add(src_key(src))
    return used


def _printed_body_words(sections: Sequence[Section], ids: Sequence[str]) -> int:
    wanted = set(ids)
    atoms: list[WordAtom] = []
    for section in sections:
        for item in section.items:
            if item.item_id is None or item.item_id not in wanted:
                continue
            words = sum(len(line.text.split()) for line in item.lines)
            atoms.append(
                WordAtom(
                    words=words,
                    role=str(item.role),
                    block_kind=item.block_kind,
                    group_id=item.group_id,
                )
            )
    return printed_atom_words(atoms, body_only=True)


def _complete_item(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    section: Section,
    item_id: str,
) -> bool:
    feature = next((one for one in plan.features if one.item_id == item_id), None)
    item = facts.get(item_id)
    if feature is None or item is None or feature.mode != "full" or item.text_extent != "full":
        return False
    if feature.cut is not None and feature.cut.kind != "full":
        return False
    emitted = {
        one.block_index
        for one in section.items
        if one.item_id == item_id
        and one.block_index is not None
        and (one.group_id or "").startswith("body:")
    }
    start = feature.cut.start_block if feature.cut is not None else 0
    headline = title_key(item.title)
    expected = {
        index
        for index, block in enumerate(item.body)
        if index >= start
        and not (block.kind == "heading" and block.text and title_key(block.text) == headline)
    }
    if expected - emitted:
        return False
    return bool(emitted) or not expected


def _text_prefix(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    sections: Sequence[Section],
    run: TextRun,
) -> tuple[int, list[str], list[Section]] | None:
    first = run.ids[0]
    homes = [index for index, section in enumerate(sections) if section.features == (first,)]
    if len(homes) != 1:
        return None
    start = homes[0]
    prefix: list[str] = []
    used: list[Section] = []
    for offset, item_id in enumerate(run.ids):
        at = start + offset
        if at >= len(sections):
            break
        section = sections[at]
        if section.features != (item_id,):
            break
        if not _complete_item(plan, facts, section, item_id):
            break
        prefix.append(item_id)
        used.append(section)
    return start, prefix, used


def _place_after(
    sections: Sequence[Section], rest: Section, index: int, desk_id: str | None
) -> list[Section]:
    after = replace(sections[index + 1], starts_page=True)
    placed = replace(rest, desk_id=desk_id)
    return [*sections[: index + 1], placed, after, *sections[index + 2 :]]
