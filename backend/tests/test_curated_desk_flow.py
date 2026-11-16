"""A plan with desks composes: each desk once, in order, and every item printed once.

The owner's decision of 16 November (plan §8.0): the paper prints its desks in the reader's
order, a desk never moves because the day is busy, and a desk with nothing new takes one
contents line and no page. These tests read the composed page plan, not the sections alone, so
a red says what a reader would see.
"""

from __future__ import annotations

from dataclasses import replace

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
