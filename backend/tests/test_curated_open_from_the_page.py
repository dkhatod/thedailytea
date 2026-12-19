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

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.editorial import EditorialPlan
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.furniture.contents import contents_pages
from app.curated.flow.furniture.desk_contents import quiet
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)
#: The two forms a paper is composed for: a second consumer proves the name is data, not
#: geometry (law 3). The phone pours one column where the sheet pours two.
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


def _opens(primitive) -> str | None:
    """The item a press on this primitive opens: what the reader reads (`input.ts`)."""
    return primitive.open_item_id or primitive.item_id


def _titles(page) -> list[tuple[str | None, str]]:
    """Each title the page prints: the item it opens, and its words."""
    return [
        (_opens(one), " ".join(line.text for line in one.lines))
        for one in page.primitives
        if one.role == "title"
    ]


def _opens_on_a_head(page) -> bool:
    """Whether the page's own signature says it opens a story on a head."""
    parts = (page.shape or "").split("|")
    return parts[0] == "reading" and len(parts) > 2 and parts[2] == "head"


@pytest.mark.parametrize("frame_id", FRAMES)
def test_a_page_that_opens_on_a_head_names_the_story_it_opens(frame_id: str) -> None:
    """A reader presses a title to open its story, so that title must name the story."""
    plan = _plan()
    composed = compose(style=STYLE, plan=plan, facts=_facts_by_id(), frame_id=frame_id)
    opened = [page for page in composed.pages if _opens_on_a_head(page) and len(page.feats) == 1]
    assert opened, f"the fixture day opens no head page at {frame_id}"
    blind = [
        (page.n, page.feats[0], _titles(page))
        for page in opened
        if page.feats[0] not in {item for item, _words in _titles(page)}
    ]
    assert blind == [], f"a head page opens a story its own title cannot open: {blind}"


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


def test_a_feature_pages_title_card_names_the_film_it_opens() -> None:
    """The watch feature prints a title card: that card opens the film, so it names it.

    A second consumer of the one rule a head states, in another form: the feature page draws
    its display type by hand (`feature_page._text`) where a head renders a style block.
    """
    from app.curated.editor.edition_plan import make_plan
    from app.services.curated_compose import compose_plans
    from tests.wall_fixtures import FORM_DESK, videos, walled_style

    style = walled_style(FORM_DESK)
    items = videos(9)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    paper = compose_plans(
        style=style, editorial=plan, facts={one.item_id: one for one in items}
    ).lead_frame
    cards = [
        page
        for page in paper.pages
        if any((one.group_id or "").startswith("feature:") for one in page.primitives)
    ]
    assert cards, "the fixture day prints no feature page"
    for page in cards:
        printed = [one for one in page.primitives if one.role == "title" and one.type == "text"]
        assert printed, f"the feature page {page.n} prints no title"
        assert all(_opens(one) for one in printed), (
            f"the feature page {page.n} prints a title that opens no item"
        )
