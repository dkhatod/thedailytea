"""The edition's one page of air, owned by the editor's decision and placed at a proven seam."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from app.curated.contracts.common import JsonScalar
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.pacing import DENSE_SECTION_ITEMS, TEXT_RUN_WORDS
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from ..block_parts import BleedEdge, Slots
from ..column_items import block_item, item_words, picture_aspect
from ..columns import Item
from ..section_types import Built, Section, Sections
from .breather_evidence import (
    _desk_assignments,
    _desk_counts,
    _desk_span,
    _head_offer,
    _offers,
    _param_text,
    _param_uint,
    _picture_keys,
    _place_after,
    _primary_ids,
    _printed_body_words,
    _reason,
    _refusal,
    _rows_eligible,
    _run_sound,
    _text_prefix,
    _unprinted,
)
from .breather_sections import OPENER as OPENER
from .breather_sections import opener_page, split_head

PLATE = "breather-plate"
SECTION = "breather"


def plate_width(
    style: Style, item: ItemFacts, width_px: int, page_px: tuple[int, int] | None
) -> int:
    aspect = picture_aspect(item)
    if page_px is None or style.beat is None or aspect <= 0:
        return width_px
    measure, height = page_px
    return max(width_px, min(measure, int(height * style.beat.rest_plate_share * aspect)))


def bleeds(
    style: Style,
    item: ItemFacts,
    page_px: tuple[int, int] | None,
    trim_px: tuple[int, int, int] | None,
) -> bool:
    aspect = picture_aspect(item)
    if page_px is None or trim_px is None or style.beat is None or aspect <= 0:
        return False
    return trim_px[0] / aspect <= page_px[1] * style.beat.rest_plate_bleed_share


def bled(
    style: Style,
    item: Item,
    facts: ItemFacts,
    values: Slots,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
    trim_px: tuple[int, int, int],
    page_px: tuple[int, int] | None = None,
) -> Item:
    trim, _, top = trim_px
    wide = block_item(
        style,
        PLATE,
        values,
        trim,
        cuts,
        item=facts,
        item_id=item.item_id,
        group_id=item.group_id,
        type_scale=type_scale,
    )
    old = next((one for one in item.parts if one.type == "picture"), None)
    new = next((one for one in wide.parts if one.type == "picture"), None)
    if old is None or new is None:
        return item
    delta = new.height_px - old.height_px
    total = item.height_px + delta
    edges: tuple[BleedEdge, ...] = ("left", "right")
    move = 0
    if SECTION in style.beat.sheet_sections and page_px is not None:  # type: ignore[union-attr]
        if total + top >= page_px[1] * style.beat.page_fill_min:  # type: ignore[union-attr]
            move = -(top + old.y_px)
            total += move
        else:
            move = max(0, (page_px[1] - total) // 2)
            total = page_px[1]
    parts = tuple(
        replace(new, x_px=0, y_px=old.y_px + move, bleed=edges)
        if one is old
        else replace(one, y_px=one.y_px + delta + move)
        if one.y_px > old.y_px
        else replace(one, y_px=one.y_px + move)
        for one in item.parts
    )
    return replace(item, parts=parts, height_px=total)


def _page_px(state: Built) -> tuple[int, int] | None:
    frame = next((one for one in state.style.frames if one.frame_id == state.frame_id), None)
    if frame is None:
        return None
    return frame.content_px, frame.height_px - frame.margin_top_px - frame.margin_bottom_px


def _trim_px(state: Built) -> tuple[int, int, int] | None:
    frame = next((one for one in state.style.frames if one.frame_id == state.frame_id), None)
    return None if frame is None else (frame.width_px, frame.margin_left_px, frame.margin_top_px)


def rest_item(
    style: Style,
    item_id: str,
    item: ItemFacts,
    cuts: Mapping[str, Cut],
    *,
    width_px: int,
    type_scale: TypeScale | None = None,
    page_px: tuple[int, int] | None = None,
    trim_px: tuple[int, int, int] | None = None,
) -> Item:
    values = item_words(style, item)
    wide = plate_width(style, item, width_px, page_px)
    plate = block_item(
        style,
        PLATE,
        values,
        wide,
        cuts,
        item=item,
        item_id=item_id,
        group_id=f"air:{item_id}",
        type_scale=type_scale,
    )
    if trim_px is not None and bleeds(style, item, page_px, trim_px):
        return bled(style, plate, item, values, cuts, type_scale, trim_px, page_px)
    shift = ((page_px[0] if page_px else wide) - wide) // 2
    if shift > 0:
        plate = replace(
            plate, parts=tuple(replace(part, x_px=part.x_px + shift) for part in plate.parts)
        )
    return plate


def _rest_section(state: Built, item_id: str, item: ItemFacts) -> Section:
    plate = rest_item(
        state.style,
        item_id,
        item,
        state.cuts,
        width_px=state.column_width,
        type_scale=state.type_scale,
        page_px=_page_px(state),
        trim_px=_trim_px(state),
    )
    return Section(
        name=SECTION,
        section_id=SECTION,
        items=(plate,),
        head=(),
        starts_page=True,
        air=True,
        stream=False,
    )


def _rows_arc(
    state: Built, sections: list[Section], params: Mapping[str, JsonScalar], slot: str, form: object
) -> Sections:
    if form != "still":
        return _refusal(state, sections, "invalid_permission", because="rows", slot=slot)
    before = _param_uint(params.get("before"))
    after = _param_uint(params.get("after"))
    if before is None or after is None:
        return _refusal(state, sections, "invalid_permission", because="rows", slot=slot)
    desks = state.plan.desks
    found = [index for index, desk in enumerate(desks) if desk.desk_id == slot]
    if len(found) != 1:
        return _refusal(state, sections, "lost_neighbor", because="rows", slot=slot, available=0)
    index = found[0]
    if index + 1 >= len(desks):
        return _refusal(state, sections, "lost_neighbor", because="rows", slot=slot, available=0)
    left, right = desks[index], desks[index + 1]
    if (
        not left.desk_id
        or not right.desk_id
        or left.desk_id == right.desk_id
        or [desk.desk_id for desk in desks].count(left.desk_id) != 1
        or [desk.desk_id for desk in desks].count(right.desk_id) != 1
    ):
        return _refusal(state, sections, "lost_neighbor", because="rows", slot=slot, available=0)
    planned_before, planned_after = _desk_counts(left), _desk_counts(right)
    if (
        planned_before < DENSE_SECTION_ITEMS
        or planned_after < DENSE_SECTION_ITEMS
        or before != planned_before
        or after != planned_after
    ):
        return _refusal(
            state,
            sections,
            "density",
            because="rows",
            slot=slot,
            before=planned_before,
            after=planned_after,
        )
    left_span = _desk_span(sections, left.desk_id)
    right_span = _desk_span(sections, right.desk_id)
    if left_span is None or right_span is None:
        return _refusal(state, sections, "lost_neighbor", because="rows", slot=slot, available=0)
    left_start, left_end = left_span
    right_start, right_end = right_span
    if right_start != left_end + 1:
        return _refusal(state, sections, "lost_neighbor", because="rows", slot=slot, available=0)
    left_ids: set[str] = set()
    for section in sections[left_start : left_end + 1]:
        left_ids |= _primary_ids(section)
    right_ids: set[str] = set()
    for section in sections[right_start : right_end + 1]:
        right_ids |= _primary_ids(section)
    if len(left_ids) < DENSE_SECTION_ITEMS or len(right_ids) < DENSE_SECTION_ITEMS:
        return _refusal(
            state,
            sections,
            "density",
            because="rows",
            slot=slot,
            before=len(left_ids),
            after=len(right_ids),
        )
    assigned = _desk_assignments(state.plan)
    eligible: list[str] = []
    for item_id in _rows_eligible(state.plan, left, right, state.plan.text_run):
        owners = assigned.get(item_id, set())
        if len(owners) != 1:
            continue
        owner = next(iter(owners))
        span_ids = left_ids if owner == left.desk_id else right_ids
        if item_id in span_ids:
            eligible.append(item_id)
    lawful, _blocked = _offers(eligible, state.facts)
    remaining = _unprinted(lawful, state.facts, _picture_keys(sections, state.drawn))
    if not remaining:
        return _refusal(
            state,
            sections,
            "spent_art",
            because="rows",
            slot=slot,
            before=len(left_ids),
            after=len(right_ids),
            available=0,
        )
    still_id = remaining[0]
    rest = _rest_section(state, still_id, state.facts[still_id])
    placed = _place_after(sections, rest, left_end, left.desk_id)
    reason = _reason(
        "art.breathing_page",
        {
            "frame": state.frame_id,
            "because": "rows",
            "slot": slot,
            "before": len(left_ids),
            "after": len(right_ids),
            "form": "still",
            "item": still_id,
        },
    )
    return Sections(placed, [reason])


def _text_arc(
    state: Built, sections: list[Section], params: Mapping[str, JsonScalar], slot: str, form: object
) -> Sections:
    if form not in (None, "still", "opener"):
        return _refusal(state, sections, "invalid_permission", because="text_run", slot=slot)
    run = state.plan.text_run
    if run is None or len(run.ids) < 2 or len(set(run.ids)) != len(run.ids):
        return _refusal(state, sections, "invalid_permission", because="text_run", slot=slot)
    if run.first != run.ids[0] or run.last != run.ids[-1] or run.articles != len(run.ids):
        return _refusal(state, sections, "invalid_permission", because="text_run", slot=slot)
    if (
        slot != run.first
        or params.get("articles") != run.articles
        or params.get("words") != run.words
    ):
        return _refusal(state, sections, "invalid_permission", because="text_run", slot=slot)
    if not _run_sound(run, state.facts):
        return _refusal(state, sections, "invalid_permission", because="text_run", slot=slot)
    if run.articles < 2 or run.words < TEXT_RUN_WORDS:
        return _refusal(
            state,
            sections,
            "density",
            because="text_run",
            slot=slot,
            articles=run.articles,
            words=run.words,
            need_words=TEXT_RUN_WORDS,
        )
    lawful, _blocked = _offers(run.ids, state.facts)
    head, _blocked_head = _head_offer(run, state.facts)
    if lawful and head is not None:
        expected_form: str | None = None
    elif lawful:
        expected_form = "still"
    elif head is not None:
        expected_form = "opener"
    else:
        return _refusal(state, sections, "invalid_permission", because="text_run", slot=slot)
    if form != expected_form:
        return _refusal(state, sections, "invalid_permission", because="text_run", slot=slot)
    found = _text_prefix(state.plan, state.facts, sections, run)
    if found is None:
        return _refusal(
            state, sections, "lost_neighbor", because="text_run", slot=slot, available=0
        )
    start, prefix, prefix_sections = found
    actual_words = _printed_body_words(prefix_sections, prefix)
    if len(prefix) < 2:
        if start + 1 >= len(sections) or sections[start + 1].features != (run.ids[1],):
            return _refusal(
                state,
                sections,
                "lost_neighbor",
                because="text_run",
                slot=slot,
                available=0,
            )
        return _refusal(
            state,
            sections,
            "density",
            because="text_run",
            slot=slot,
            articles=len(prefix),
            words=actual_words,
            need_words=TEXT_RUN_WORDS,
        )
    if actual_words < TEXT_RUN_WORDS:
        return _refusal(
            state,
            sections,
            "density",
            because="text_run",
            slot=slot,
            articles=len(prefix),
            words=actual_words,
            need_words=TEXT_RUN_WORDS,
        )
    still_lawful, _still_blocked = _offers(prefix, state.facts)
    printed = _picture_keys(sections, state.drawn)
    remaining = _unprinted(still_lawful, state.facts, printed)
    permit_still = expected_form in (None, "still")
    permit_head = expected_form in (None, "opener")
    if permit_still and remaining:
        still_id = remaining[0]
        rest = _rest_section(state, still_id, state.facts[still_id])
        placed = _place_after(sections, rest, start, sections[start].desk_id)
        reason = _reason(
            "art.breathing_page",
            {
                "frame": state.frame_id,
                "because": "text_run",
                "slot": slot,
                "articles": len(prefix),
                "words": actual_words,
                "form": "still",
                "item": still_id,
            },
        )
        return Sections(placed, [reason])
    if not permit_head:
        return _refusal(
            state,
            sections,
            "spent_art",
            because="text_run",
            slot=slot,
            available=0,
        )
    target_index = start + 1
    target = sections[target_index]
    _own, mast = split_head(target)
    opener = opener_page(target)
    if opener is None:
        return _refusal(
            state,
            sections,
            "inseparable_head",
            because="text_run",
            slot=slot,
            available=0,
        )
    opened = replace(target, head=mast, starts_page=True)
    placed = [*sections[:target_index], opener, opened, *sections[target_index + 1 :]]
    reason = _reason(
        "art.breathing_page",
        {
            "frame": state.frame_id,
            "because": "text_run",
            "slot": slot,
            "articles": len(prefix),
            "words": actual_words,
            "form": "opener",
            "item": run.ids[1],
        },
    )
    return Sections(placed, [reason])


def arc(state: Built) -> Sections:
    sections = list(state.sections)
    move = next((one for one in state.plan.art.moves if one.code == "breathing_page"), None)
    if move is None or not move.on:
        return Sections(sections)
    params = move.params
    because = _param_text(params.get("because"))
    slot = _param_text(params.get("slot"))
    if state.plan.art.print_safe:
        return _refusal(state, sections, "print_safe", because=because, slot=slot)
    if state.plan.kind == "rundown":
        return _refusal(state, sections, "rundown", because=because, slot=slot)
    if because not in ("rows", "text_run") or not slot:
        return _refusal(state, sections, "invalid_permission", because=because, slot=slot)
    form = params.get("form")
    if form is not None and form not in ("still", "opener"):
        return _refusal(state, sections, "invalid_permission", because=because, slot=slot)
    if because == "rows":
        return _rows_arc(state, sections, params, slot, form)
    return _text_arc(state, sections, params, slot, form)
