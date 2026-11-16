"""`app.curated.flow`: the lead's head, and its body poured through two columns.

Step 1's proof is one long article set by the server (plan step 1). These tests hold
the three claims that make the page plan worth drawing: every block prints once and
in order, a heading is never left alone at a column foot, and a line the reader
draws cannot be wider than the box the server gave it.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.page_plan import PagePlan, Primitive
from app.curated.flow import compose_lead
from app.curated.flow.columns import Item, fill_column
from app.curated.styles import load_style
from app.curated.typeset import load_cut
from tests.curated_fixture import load_editions, load_facts

#: The edition whose lead is the long article with headings and quotes (page kit §7.2).
EDITION = "days-reading"
LEAD = "d-reading-r1"


def compose(edition: str = EDITION) -> PagePlan:
    """The real style and the committed width tables: this is step 1's own proof."""
    style = load_style()
    plan = next(p for p in load_editions() if p.edition_id == edition)
    cuts = {font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()}
    return compose_lead(style=style, plan=plan, facts=load_facts(), cuts=cuts)


def _text_lines(plan: PagePlan) -> list[tuple[int, str, list[Any]]]:
    """(page n, role, lines) for every text primitive, in reading order."""
    return [
        (page.n, primitive.role, primitive.lines)
        for page in plan.pages
        for primitive in page.primitives
        if primitive.type == "text"
    ]


def test_the_lead_prints_across_more_than_one_page() -> None:
    """Plan step 1: the long article prints across two pages, not one and not ten."""
    plan = compose()
    assert len(plan.pages) >= 2
    assert [page.n for page in plan.pages] == list(range(1, len(plan.pages) + 1))
    assert all(page.section == "lead" for page in plan.pages)


def test_every_body_block_prints_once_in_its_own_order() -> None:
    """The proof that the pour lost nothing: each block appears, once, in the order set."""
    plan = compose()
    seen = [
        primitive.block_index
        for page in plan.pages
        for primitive in page.primitives
        if primitive.block_index is not None
    ]
    body = load_facts()[LEAD].body
    assert sorted(set(seen)) == list(range(len(body)))
    assert seen == sorted(seen), "a block printed out of order"


def test_each_paragraph_prints_its_own_words_and_no_others() -> None:
    """A paragraph's stored lines rejoin to the paragraph, so nothing is dropped."""
    plan = compose()
    body = load_facts()[LEAD].body
    for index, block in enumerate(body):
        if block.kind != "paragraph":
            continue
        printed = " ".join(line.text for line in _lines_of(plan, index))
        assert printed == " ".join(block.text.split())


def _lines_of(plan: PagePlan, block_index: int) -> list[Any]:
    """Every stored line of one body block, in the order it draws."""
    return [
        line
        for page in plan.pages
        for primitive in page.primitives
        if primitive.block_index == block_index
        for line in primitive.lines
    ]


def test_a_column_never_ends_on_a_heading() -> None:
    """Page kit §3: a heading moves with the two lines after it, never alone at a foot."""
    plan = compose()
    for page in plan.pages:
        for column in _columns(page.primitives):
            assert column[-1].role != "heading", f"page {page.n} ends a column on a heading"


def _columns(primitives: list[Primitive]) -> list[list[Primitive]]:
    """The text primitives of each column, top to bottom, in the order they draw."""
    columns: dict[int, list[Primitive]] = {}
    for primitive in primitives:
        if primitive.type == "text":
            columns.setdefault(primitive.x_px, []).append(primitive)
    return [sorted(items, key=lambda p: p.y_px) for items in columns.values()]


def test_a_page_never_prints_a_jump_line() -> None:
    """Page kit §4, the owner's decision of 16 November: no "Continued on/from page N".

    The labels went everywhere and the space they took went back to the text; a reader who
    loses their place has the folio's page number, which every page already prints. The words
    are B's (`words.json` drops `continue.on`/`continue.from` the moment nothing reads them).
    """
    plan = compose()
    printed = [
        line.text
        for page in plan.pages
        for primitive in page.primitives
        for line in primitive.lines
    ]
    jumps = [text for text in printed if text.startswith("Continued from page")]
    assert not jumps, jumps
    assert not any(text.startswith("Continued on page") for text in printed)


def _labels(page: Any) -> list[str]:
    return [
        line.text
        for primitive in page.primitives
        if primitive.role == "label"
        for line in primitive.lines
    ]


def test_no_stored_line_is_wider_than_its_box() -> None:
    """Decision 2.1: the width the server stores is the width the reader may draw."""
    plan = compose()
    for page in plan.pages:
        for primitive in page.primitives:
            for line in primitive.lines:
                assert line.width_px <= primitive.w_px


def test_a_line_box_stacks_on_its_own_line_and_stays_in_its_primitive() -> None:
    """Interface item 5: line i draws at `y_px + i * line_px`, so the box holds the run."""
    plan = compose()
    for page in plan.pages:
        for primitive in page.primitives:
            if primitive.type != "text":
                continue
            assert primitive.line_px is not None
            assert primitive.h_px == len(primitive.lines) * primitive.line_px


def test_nothing_prints_below_the_frame() -> None:
    """The frame is fixed and the content never makes it grow (page kit §2)."""
    plan = compose()
    for page in plan.pages:
        for primitive in page.primitives:
            assert primitive.y_px + primitive.h_px <= 1123 - 75
            assert primitive.x_px + primitive.w_px <= 794 - 74


def test_the_head_spans_the_columns_and_prints_once() -> None:
    """Page kit §7.2: title, credit and deck, then the picture, across both columns."""
    plan = compose()
    first = plan.pages[0]
    head = [
        p
        for p in first.primitives
        if p.item_id is None and p.role in ("title", "credit", "deck", "picture")
    ]
    assert [p.role for p in head] == ["title", "credit", "deck", "picture"]
    assert {p.w_px for p in head if p.type == "text"} == {646}
    assert head[-1].w_px <= 646
    assert not any(p.role == "title" for page in plan.pages[1:] for p in page.primitives)


def test_the_plan_is_a_valid_page_plan() -> None:
    """The composer's output is the contract's document, not a lookalike."""
    plan = compose()
    assert PagePlan.model_validate(plan.model_dump()) == plan
    assert plan.frame_id == "a4"
    assert plan.palette.stock == "#31423a"


def test_a_quote_that_does_not_fit_opens_the_next_column() -> None:
    """Page kit §7.3: the quote waits for the top of the next column and the text runs on."""
    first = Item(kind="line", height_px=24, first_line=1, whole_block_lines=4, block_index=0)
    quote = Item(kind="quote", height_px=200, block_index=1)
    after = Item(kind="line", height_px=24, first_line=2, whole_block_lines=4, block_index=0)
    filled = fill_column([first, quote, after], 0, 120)
    assert [item.kind for item in filled.items] == ["line", "line"]
    assert filled.held == (quote,)
    assert filled.next_index == 3


def test_a_gap_is_dropped_at_the_top_of_a_column() -> None:
    """Page kit §7.3: a gap is dropped at the top and at the foot of a column."""
    gap = Item(kind="gap", height_px=12)
    line = Item(kind="line", height_px=24, first_line=0, whole_block_lines=1)
    filled = fill_column([gap, line], 0, 912)
    assert [item.kind for item in filled.items] == ["line"]
    assert filled.used_px == 24


def test_the_first_line_of_a_paragraph_is_not_left_alone_at_a_foot() -> None:
    """Page kit §7.3: no single line of a paragraph at a foot, so two lines move."""
    first = Item(kind="line", height_px=24, first_line=0, whole_block_lines=5)
    second = Item(kind="line", height_px=24, first_line=1, whole_block_lines=5)
    assert list(fill_column([first, second], 0, 24).items) == []
    assert len(fill_column([first, second], 0, 48).items) == 2
