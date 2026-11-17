"""The paper's desks: each one printed once, in its own format (plan §8.0).

The owner's decision of 16 November: a paper prints its desks — News, Local, Watching,
Listening, Long reads, More — in the reader's order, every day. A busy day gives a desk more
room; it never moves the desk. A desk with nothing new prints one line in the contents and no
page.

This module is the procedure that walks the desks; `sections.py` still builds one section and
`desks.py` still knows the formats. It sits here, and not in `sections.py`, because the two
responsibilities are different: the builder builds a section, this decides which sections a day
has. The names it reads from the builder are its own working state, the same ones `build()`
uses on the legacy path; importing them keeps one implementation of a feature's sections.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from app.curated.contracts.editorial import Feature

from .desks import (
    DESK_BLOCK_PX,
    NEWS_COLUMNS,
    DeskPlan,
    format_items,
    returned_rows,
    watch_arrangement,
)
from .desks import more as desk_more
from .desks import opener as desk_opener
from .desks import rows as desk_rows
from .errors import FlowError
from .sections import (
    SECTION_ARTICLE,
    _article,
    _Built,
    _flush_notices,
    _lead,
    _mixed,
    _notices,
    _ordered,
    _place,
    _section,
    _section_id,
)


def build_desks(state: _Built) -> None:
    """Every desk of the plan, in the order it gives, each in its own format (§8.0).

    A desk prints its front, then what it owns: its features by the style's section rules, its
    briefs, its events, its stills or its digest rows. A notice run flushes inside its desk, so
    neither a run nor a tempo yield crosses a desk boundary, and a desk with nothing new prints
    no page: the contents says its one line (DK0382's brief).
    """
    plan = state.plan
    width = min(DESK_BLOCK_PX, state.frame_width)
    for desk in plan.desks:
        state.desk_id = desk.desk_id
        owned = set(desk.item_ids)
        features = [f for f in _ordered(plan) if f.item_id in owned] if plan.features else []
        lead = next((f for f in features if f.item_id == plan.lead), None)
        start = len(state.sections)
        if desk.format == "feature":
            # A feature desk is the old paper: the style's own sections, then its row list.
            print_features(state, features)
            _flush_notices(state)
            items = desk_rows(
                state.style,
                desk,
                state.facts,
                desk_groups(state, desk),
                width=width,
                cuts=state.cuts,
                type_scale=state.type_scale,
            )
            _append_rows(state, desk, items, width)
        else:
            # Every other format prints every item it owns in that format's own shape. A
            # briefing lets the lead open the desk above its briefs (desks.html, page 3); every
            # other feature prints as a row of that format, because that is the format's shape.
            if lead is not None:
                print_features(state, [lead])
            ids = [
                one
                for one in _desk_item_ids(state, desk)
                if (lead is None or one != lead.item_id) and one not in state.paired
            ]
            arrangement = state.arrangements.get(desk.desk_id, "")
            if desk.format == "watch_grid":
                items = watch_arrangement(
                    state.style,
                    state.facts,
                    ids,
                    arrangement=arrangement,
                    width=state.column_width,
                    cuts=state.cuts,
                    type_scale=state.type_scale,
                    desk_id=desk.desk_id,
                )
                _append_rows(state, desk, items, None)
            else:
                columned = arrangement in (NEWS_COLUMNS, "digest_columns")
                band = None if columned else width
                items = format_items(
                    state.style,
                    desk,
                    state.facts,
                    desk_groups(state, desk),
                    ids,
                    width=state.column_width if band is None else width,
                    cuts=state.cuts,
                    type_scale=state.type_scale,
                )
                _append_rows(state, desk, items, band)
        tail = desk_more(
            state.style,
            plan,
            desk,
            state.facts,
            width=width,
            cuts=state.cuts,
            type_scale=state.type_scale,
        )
        if tail:
            _append_rows(state, desk, tail, width)
        # A cover that could not hold the lead's pairing hands its items here, after the lead
        # (`_lead` fills `state.returned` while it prints): the desk that owns them prints rows.
        returned = [one for one in state.returned if one in owned]
        if returned:
            state.returned = [one for one in state.returned if one not in owned]
            _append_rows(
                state,
                desk,
                returned_rows(
                    state.style,
                    state.facts,
                    returned,
                    width=width,
                    cuts=state.cuts,
                    type_scale=state.type_scale,
                ),
                width,
            )
        if len(state.sections) == start:
            # Nothing printed: the desk takes one line in the contents and no page (§8.0).
            continue
        _open_section(state, start, desk)
    state.desk_id = None


def _desk_item_ids(state: _Built, desk: DeskPlan) -> list[str]:
    """Every item the desk owns, in the plan's reading order, once each."""
    order = [*state.plan.order, *desk.item_ids]
    seen: set[str] = set()
    out: list[str] = []
    for item_id in order:
        if item_id in desk.item_ids and item_id not in seen and item_id in state.facts:
            seen.add(item_id)
            out.append(item_id)
    return out


def _append_rows(state: _Built, desk: DeskPlan, items: list, width_px: int | None) -> None:
    """One section of the desk's own rows, in its format: the desk's items in that shape."""
    if not items:
        return
    state.sections.append(
        _section(
            state,
            name=desk.format,
            section_id=desk.format,
            items=tuple(items),
            width_px=width_px,
        )
    )


def _open_section(state: _Built, start: int, desk: DeskPlan) -> None:
    """A section's opener stands at the top of the page where the section starts (§8.0).

    There are no divider pages (the owner's decision of 16 November 2026): the opener is the
    head of the section's own first section — its name, today's count and its minutes — and
    the section's items follow on the same page. `starts_page` keeps a section from opening
    under the last one.
    """
    parts = desk_opener(
        state.style,
        desk,
        state.facts,
        _desk_item_ids(state, desk),
        count=len(desk.item_ids),
        width=state.frame_width,
        cuts=state.cuts,
        type_scale=state.type_scale,
    )
    first = state.sections[start]
    # The section's own head moves down by the opener: two blocks each start at y 0, and a
    # head that is not moved prints on top of the opener (the lead's title over "News").
    moved = sum(part.height_px + part.glue_px for part in parts)
    state.sections[start] = replace(
        first,
        head=tuple(parts) + tuple(replace(part, y_px=part.y_px + moved) for part in first.head),
        starts_page=True,
    )


def print_features(state: _Built, features: Sequence[Feature]) -> None:
    """Each feature printed by the section the style's rules give it, in this order."""
    for feature in features:
        item = state.facts.get(feature.item_id)
        if item is None:
            raise FlowError(f"the plan features `{feature.item_id}`, which the facts lack")
        # No note prints on a page any more (the owner's decision, 16 November): a reason sits
        # in the editorial plan, where the reader shows it behind a tap.
        feature_notes: list = []
        if feature.item_id == state.plan.lead:
            _lead(state, feature, item, feature_notes)
        elif _section_id(state.style, feature, item) == SECTION_ARTICLE:
            _flush_notices(state)
            _article(state, feature, item, feature_notes)
        elif not item.body:
            _place(state, _notices(state).add(feature, item, feature_notes))
        else:
            _flush_notices(state)
            _mixed(state, feature, item, feature_notes)


def desk_groups(state: _Built, desk: DeskPlan) -> list[tuple[str, list[str]]]:
    """The desk's rows, in the plan's own group order, without the items already printed.

    A feature prints as its section and a pairing line prints with its feature, so neither
    returns as a row. The groups are the rundown's own: the reading order of every item the
    desks did not feature.
    """
    features = {feature.item_id for feature in state.plan.features}
    paired = set(state.paired)
    groups: list[tuple[str, list[str]]] = []
    for group in state.plan.rundown:
        ids = [
            item_id
            for item_id in group.item_ids
            if item_id in desk.item_ids
            and item_id in state.facts
            and item_id not in features
            and item_id not in paired
        ]
        if ids:
            label = state.style.labels.get(f"sections.{group.group_id}", group.group_id)
            groups.append((label, ids))
    return groups
