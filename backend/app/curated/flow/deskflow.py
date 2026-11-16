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

from app.curated.contracts.editorial import Feature

from .desks import DESK_BLOCK_PX, DeskPlan, returned_rows
from .desks import front as desk_front
from .desks import more as desk_more
from .desks import rows as desk_rows
from .errors import FlowError
from .leadhead import Note
from .sections import (
    SECTION_ARTICLE,
    SECTION_DESK,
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
    for number, desk in enumerate(plan.desks, start=1):
        state.desk_id = desk.desk_id
        owned = set(desk.item_ids)
        features = [f for f in _ordered(plan) if f.item_id in owned] if plan.features else []
        items = desk_rows(
            state.style,
            desk,
            state.facts,
            desk_groups(state, desk),
            width=width,
            cuts=state.cuts,
            type_scale=state.type_scale,
        )
        tail = desk_more(
            state.style,
            plan,
            desk,
            width=width,
            cuts=state.cuts,
            type_scale=state.type_scale,
        )
        returned = [one for one in state.returned if one in owned]
        if not features and not items and not tail and not returned:
            state.desk_id = None
            continue
        state.sections.append(
            _section(
                state,
                name=SECTION_DESK,
                section_id=SECTION_DESK,
                items=(),
                head=desk_front(
                    state.style,
                    desk,
                    number=number,
                    count=len(desk.item_ids),
                    width=state.frame_width,
                    cuts=state.cuts,
                    type_scale=state.type_scale,
                ),
                starts_page=True,
            )
        )
        print_features(state, features)
        _flush_notices(state)
        # A cover that could not hold the lead's pairing hands its items here, after the lead
        # (`_lead` fills `state.returned` while it prints): the desk that owns them prints rows.
        returned = [one for one in state.returned if one in owned]
        if returned:
            state.returned = [one for one in state.returned if one not in owned]
            items.extend(
                returned_rows(
                    state.style,
                    state.facts,
                    returned,
                    width=width,
                    cuts=state.cuts,
                    type_scale=state.type_scale,
                )
            )
        if items or tail:
            state.sections.append(
                _section(
                    state,
                    name=desk.format,
                    section_id=desk.format,
                    items=(*items, *tail),
                    width_px=width,
                )
            )
    state.desk_id = None


def print_features(state: _Built, features: Sequence[Feature]) -> None:
    """Each feature printed by the section the style's rules give it, in this order."""
    for feature in features:
        item = state.facts.get(feature.item_id)
        if item is None:
            raise FlowError(f"the plan features `{feature.item_id}`, which the facts lack")
        feature_notes = notes(state, feature)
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


def notes(state: _Built, feature: Feature) -> list[Note]:
    """This feature's reasons, numbered through the edition in page order (§5)."""
    out: list[Note] = []
    for reason in feature.reasons:
        state.notes += 1
        text = state.style.reason_text.get(reason.code)
        sentence = text.says if text is not None else ""
        for name, value in reason.params.items():
            sentence = sentence.replace("{" + name + "}", str(value))
        control = (
            state.style.labels.get(f"setby.{text.control.lower()}", text.control)
            if text is not None
            else ""
        )
        out.append(Note(n=state.notes, item_id=feature.item_id, sentence=sentence, control=control))
    return out
