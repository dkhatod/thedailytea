"""A plan with desks composes: each desk once, in order, and every item printed once.

The owner's decision of 16 November (plan §8.0): the paper prints its desks in the reader's
order, a desk never moves because the day is busy, and a desk with nothing new takes one
contents line and no page. These tests read the composed page plan, not the sections alone, so
a red says what a reader would see.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.curated.critic import check
from app.curated.critic.rules.base import Context
from app.curated.critic.rules.membership import once
from app.curated.editor import edit
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.flow.sections import build
from app.curated.styles import load_style
from tests.test_curated_editor import edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _desk_plan(*pool):
    """An explicit desk mapping for a hand-made pool, as the editor builds it."""
    return edit(replace(edition(*pool), source_desks={}))


def _texts(composed) -> list[str]:
    """Every text a page prints, one string a text primitive."""
    return [
        " ".join(line.text for line in primitive.lines)
        for page in composed.pages
        for primitive in page.primitives
        if primitive.type == "text" and primitive.lines
    ]


def _pool():
    return [facts("short", minutes=4), facts("long", minutes=15), facts("video", kind="video")]


def test_a_desk_plan_prints_every_desk_front_once_in_the_plan_order() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    by_id = {item.item_id: item for item in pool}
    composed = compose(style=STYLE, plan=plan, facts=by_id)
    fronts = [text for text in _texts(composed) if text.startswith("Desk ")]
    expected = [
        f"Desk {number} · {STYLE.labels[f'desk.format.{desk.format}']}"
        for number, desk in enumerate(plan.desks, start=1)
        if desk.item_ids
    ]
    assert fronts == expected
    names = [desk.name for desk in plan.desks if desk.item_ids]
    assert all(
        sum(desk.name in text for text in _texts(composed)) >= 1
        for desk in plan.desks
        if desk.item_ids
    )
    assert names


def test_every_item_prints_once_and_no_item_is_foreign() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    by_id = {item.item_id: item for item in pool}
    composed = compose(style=STYLE, plan=plan, facts=by_id)
    assert not once(Context.of(composed, plan, by_id, STYLE)), "no item lost or printed twice"


def test_no_section_crosses_a_desk_boundary() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    by_id = {item.item_id: item for item in pool}
    sections = build(
        STYLE,
        plan,
        by_id,
        CUTS,
        frame_width=STYLE.frames[0].content_px,
        column_width=STYLE.frames[0].columns_px[0],
    )
    order: list[str] = []
    for section in sections:
        assert section.desk_id is not None, section.name
        if not order or order[-1] != section.desk_id:
            order.append(section.desk_id)
    assert len(order) == len(set(order)), f"a desk printed twice: {order}"
    expected = [desk.desk_id for desk in plan.desks if desk.item_ids]
    assert order == expected


def test_an_empty_desk_takes_one_contents_line_and_no_page() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    empty = [desk for desk in plan.desks if not desk.item_ids]
    assert empty, "the hand-made pool leaves a desk empty"
    by_id = {item.item_id: item for item in pool}
    composed = compose(style=STYLE, plan=plan, facts=by_id)
    texts = _texts(composed)
    for desk in empty:
        number = [one.desk_id for one in plan.desks].index(desk.desk_id) + 1
        assert not [text for text in texts if text.startswith(f"Desk {number} · ")], desk.name
        assert any(desk.name in text for text in texts), f"{desk.name} keeps its line"
    assert texts.count(STYLE.labels["desk.empty.no_new_items"]) == len(empty)


def test_a_plan_without_desks_builds_the_legacy_sections() -> None:
    pool = _pool()
    plan = edit(edition(*pool))
    assert plan.desks == []
    by_id = {item.item_id: item for item in pool}
    sections = build(
        STYLE,
        plan,
        by_id,
        CUTS,
        frame_width=STYLE.frames[0].content_px,
        column_width=STYLE.frames[0].columns_px[0],
    )
    assert sections and all(section.desk_id is None for section in sections)


def _captured_days():
    """Every captured day the station composes: the legacy plan and its desk paper."""
    from app.curated.dev import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the private corpus is not available")
    return [
        (name, plan, {item.item_id: item for item in pool})
        for name, plan, pool in review.real_day_plans()
    ]


def _desk_sections(plan, facts, frame):
    return build(
        STYLE,
        plan,
        facts,
        CUTS,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
    )


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_captured_days_desks_print_in_order_and_every_item_once(frame_id: str) -> None:
    frame = next(one for one in STYLE.frames if one.frame_id == frame_id)
    failures: list[str] = []
    for name, plan, day_facts in _captured_days():
        if not plan.desks:
            continue
        composed = compose(style=STYLE, plan=plan, facts=day_facts, frame_id=frame_id)
        for row in once(Context.of(composed, plan, day_facts, STYLE)):
            failures.append(f"{name}/{frame_id}: {row.code} {row.params}")
        sections = _desk_sections(plan, day_facts, frame)
        order: list[str] = []
        for section in sections:
            if section.desk_id is None:
                failures.append(f"{name}/{frame_id}: `{section.name}` belongs to no desk")
            elif not order or order[-1] != section.desk_id:
                order.append(section.desk_id)
        expected = [desk.desk_id for desk in plan.desks if desk.item_ids]
        if order != expected:
            failures.append(f"{name}/{frame_id}: desks ran {order}, the plan gives {expected}")
    assert not failures, failures


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_desk_paper_does_not_print_more_than_its_sitting(frame_id: str) -> None:
    days = {name: (plan, day_facts) for name, plan, day_facts in _captured_days()}
    failures: list[str] = []
    for name, (plan, day_facts) in days.items():
        if "-desks" not in name:
            continue
        legacy_name = name.replace("-desks", "").replace("-refetched", "")
        legacy = days.get(legacy_name)
        if legacy is None:
            continue
        if plan.extent.read + plan.extent.watch + plan.extent.listen == 0:
            # The desk editor states a zero extent for a rundown edition (out of this lane:
            # `editor/desk_plan.py`), so there is no sitting to compare against until it does.
            continue
        composed = compose(style=STYLE, plan=plan, facts=day_facts, frame_id=frame_id)
        before = compose(style=STYLE, plan=legacy[0], facts=legacy[1], frame_id=frame_id)
        was = [row.code for row in check(before, legacy[0], legacy[1], STYLE)].count(
            "length.over_sitting"
        )
        now = [row.code for row in check(composed, plan, day_facts, STYLE)].count(
            "length.over_sitting"
        )
        if now > was:
            failures.append(f"{name}/{frame_id}: {now} editions over the sitting, was {was}")
    assert not failures, failures
