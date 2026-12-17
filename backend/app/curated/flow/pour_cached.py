"""Content-addressed pour results for one compose request.

The settle ratchet moves one body's cut end per pass; the recipe pass pours each owned
section on its own, and every other section's pour is the same bytes as the pass before. This
wrapper memoises `flow.pour.pour` keyed on the exact content it reads: the style and frame
digests, the cut table ids, the edition, the offset/reserve/page bound, and the content of
every section (items, head parts, groups, labels and flags). A section whose builder carries
an unpinnable object (a page filler, a closure head, an offer list) is not cached and the
pour runs whole.

Memo lives in the request's `MeasureMemo` (`hits["pour"]` / `misses["pour"]`), dies with the
request, and only shares immutable pages: the caller receives a fresh `Poured` with copied
lists.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence
from typing import Any

from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from . import memo as memo_mod
from .plan import Edition
from .pour import Poured
from .pour import pour as _pour_uncached
from .section_types import Section

POUR_VERSION = "pour-v1"


def _value_key(value: Any, memo: memo_mod.MeasureMemo) -> Any:
    """A hashable content key: scalars by value, frozen models by their cached digest."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, tuple):
        return tuple(_value_key(one, memo) for one in value)
    if isinstance(value, dict):
        return tuple(sorted((str(k), _value_key(v, memo)) for k, v in value.items()))
    if hasattr(value, "model_dump_json"):
        return memo.digest(value)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        hit = memo.pour_objs.get(id(value))
        if hit is not None and hit[0] is value:
            return hit[1]
        built = (
            type(value).__name__,
            tuple(
                (one.name, _value_key(getattr(value, one.name), memo))
                for one in dataclasses.fields(value)
            ),
        )
        memo.pour_objs[id(value)] = (value, built)
        return built
    return id(value)


def _item_key(item: Any, memo: memo_mod.MeasureMemo) -> tuple[Any, ...]:
    """The content key of one column item, every field by value or cached digest."""
    return (
        type(item).__name__,
        _value_key(item.height_px, memo),
        item.kind,
        item.role,
        _value_key(item.lines, memo),
        _value_key(item.glyphs, memo),
        item.block_index,
        item.block_kind,
        item.first_line,
        item.whole_block_lines,
        item.keep_with,
        item.tie,
        item.cut,
        item.size_px,
        item.line_px,
        item.initial_lines,
        item.initial_text,
        item.initial_w_px,
        item.initial_font_px,
        item.tone,
        _value_key(item.parts, memo),
        item.item_id,
        item.group_id,
        item.note_n,
        _value_key(item.end_mark, memo),
        _value_key(item.finding, memo),
    )


def _section_key(section: Section, memo: memo_mod.MeasureMemo) -> tuple[Any, ...] | None:
    """A hashable content key for one section, or None when it carries a callable/live object."""
    if (
        section.head_of is not None
        or section.pages is not None
        or section.offers is not None
        or section.groups
    ):
        return None
    key = (
        section.name,
        section.section_id,
        tuple(_item_key(one, memo) for one in section.items),
        _value_key(section.head, memo),
        section.features,
        section.rids,
        section.label,
        section.starts_page,
        section.air,
        section.stock,
        section.stock_ground,
        section.stream,
        section.head_below_px,
        tuple(sorted(section.feature_groups.items())),
        section.width_px,
        section.desk_id,
        None if section.finding is None else memo.digest(section.finding),
    )
    try:
        hash(key)
    except TypeError:
        return None
    return key


def _key(
    sections: Sequence[Section],
    style: Style,
    frame: Frame,
    cuts: Mapping[str, Cut],
    edition: Edition,
    offset: int,
    reserve_px: int,
    max_pages: int | None,
    memo: memo_mod.MeasureMemo,
) -> tuple[Any, ...] | None:
    keys: list[tuple[Any, ...]] = []
    for section in sections:
        one = _section_key(section, memo)
        if one is None:
            return None
        keys.append(one)
    return (
        POUR_VERSION,
        memo.digest(style),
        memo.digest(frame),
        tuple(sorted(str(one) for one in cuts)),
        edition.edition_id,
        edition.section,
        edition.item_id,
        offset,
        reserve_px,
        max_pages,
        tuple(keys),
    )


def pour(
    sections: Sequence[Section],
    *,
    style: Style,
    frame: Frame,
    cuts: Mapping[str, Cut],
    edition: Edition,
    offset: int,
    reserve_px: int = 0,
    max_pages: int | None = None,
) -> Poured:
    """`flow.pour.pour`, unchanged section pours served from the request memo."""
    memo = memo_mod.active()
    key = (
        _key(sections, style, frame, cuts, edition, offset, reserve_px, max_pages, memo)
        if memo is not None
        else None
    )
    if memo is not None and key is not None:
        hit = memo.pours.get(key)
        if hit is not None:
            memo.pours.move_to_end(key)
            memo.hits["pour"] += 1
            return _fresh(hit)
    poured = _pour_uncached(
        sections,
        style=style,
        frame=frame,
        cuts=cuts,
        edition=edition,
        offset=offset,
        reserve_px=reserve_px,
        max_pages=max_pages,
    )
    if memo is not None and key is not None:
        memo.misses["pour"] += 1
        memo.pours[key] = _fresh(poured)
        memo._bounded(memo.pours)
    return _fresh(poured)


def _fresh(poured: Poured) -> Poured:
    """A new `Poured` with copied lists: a caller can never mutate the cached entry."""
    return Poured(
        pages=list(poured.pages),
        end_room_px=poured.end_room_px,
        crowns=list(poured.crowns),
        reached=list(poured.reached),
    )
