"""A page opens what it prints: the title names the story, the contents row names its page.

The reader opens an item only from a primitive that names it (`data-article-control`, the
one funnel `input.ts` owns), and it turns to a page only from a primitive that states that
page. Both facts are the plan's to state: the reader measures nothing and guesses nothing.

The defect this file pins (7 December 2026, p3 of a live edition): a section head is written
by `write.head_primitives`, which names no item, so the lead's own title — the one a reader
presses to open the story — named nothing and a press did nothing. A head's subtitle
(`role="heading"`, a reason note) named the story and opened it, so the paper answered the
smaller target and refused the bigger one.

These tests read the composed page and the shape the plan states, exactly what the reader
reads: a page whose shape says it opens on a head must name the one feature it prints.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.contents import contents_pages
from app.curated.flow.furniture.desk_contents import quiet
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)
FRAMES = ("a4", "phone")


def _pool():
    """A day with a lead, a second read and one video: the three ways a page opens a story."""
    return [
        facts("a1", minutes=6, source="src1"),
        facts("a2", minutes=3, source="src2"),
        facts("v1", kind="video", source="src3"),
    ]


def _plan() -> EditorialPlan:
    pool = _pool()
    return edit(edition(*pool, source_desks={"src1": "news", "src2": "news", "src3": "watching"}))


def _facts_by_id() -> dict:
    return {item.item_id: item for item in _pool()}


def _frame(frame_id: str):
    return next(one for one in STYLE.frames if one.frame_id == frame_id)


@pytest.mark.parametrize("frame_id", FRAMES)
def test_a_contents_row_states_the_page_it_points_at(frame_id: str) -> None:
    """A desk's contents row is a pointer: its name and its page number carry the page."""
    plan = _plan()
    by_id = _facts_by_id()
    pages = {desk.desk_id: 3 + index for index, desk in enumerate(plan.desks)}
    composed = contents_pages(STYLE, plan, by_id, CUTS, _frame(frame_id), desk_pages=pages)
    printed = [
        one
        for page in composed
        for one in page.primitives
        if one.lines and one.group_id == "contents:list"
    ]
    assert printed, f"the contents prints no row at {frame_id}"
    for desk in (one for one in plan.desks if not quiet(one)):
        number = pages[desk.desk_id]
        named = [one for one in printed if " ".join(line.text for line in one.lines) == desk.name]
        assert named, f"{desk.name} prints no row at {frame_id}"
        assert [one.page_ref for one in named] == [number] * len(named), (
            f"{desk.name}'s row does not point at page {number} at {frame_id}"
        )
        numbers = [
            one for one in printed if " ".join(line.text for line in one.lines) == str(number)
        ]
        assert numbers and all(one.page_ref == number for one in numbers), (
            f"page {number} is not printed as a pointer at {frame_id}"
        )


def test_a_feature_row_states_its_page() -> None:
    """A paper without desks lists its reads: the row's own page is what it points at."""
    plan = edit(edition(*_pool()[:2], source_desks={"src1": "news"})).model_copy(
        update={"desks": ()}
    )
    by_id = _facts_by_id()
    composed = contents_pages(STYLE, plan, by_id, CUTS, _frame("a4"), refs={"a1": 3, "a2": 5})
    printed = [
        one
        for page in composed
        for one in page.primitives
        if one.lines and one.group_id == "contents:list"
    ]
    for item_id, page_n in (("a1", 3),):
        row = [one for one in printed if one.item_id == item_id]
        assert row, f"the contents prints no row for {item_id}"
        assert all(one.page_ref == page_n for one in row), (
            f"{item_id}'s contents row does not point at page {page_n}"
        )
        numbers = [
            one for one in printed if " ".join(line.text for line in one.lines) == str(page_n)
        ]
        assert numbers and all(one.page_ref == page_n for one in numbers)
