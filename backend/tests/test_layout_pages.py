"""The printed page: page identity, the ceiling, and cut-by-name overflow.

Regression tests for the four defects the composer review found
(TASK-DK0072). Each one fails on the code before the fix:

- **A** the paper's first page is skipped when the opening story cannot start
  inside the masthead's rows, so no page carries the nameplate and every page
  number shifts by one;
- **B** the ceiling guard leaves the block cursor at row 0 on a full page, so
  the next item lands on top of the last one (an `overlap` contract error, so
  the edition is never written);
- **C** a story tail that drains at the ceiling disappears with no record: the
  item prints as one part of one, not on the Left out page, and with no
  "cut for space" foot line;
- **D** a section that starts below another on a shared sheet can put the
  page's first placement at row 4, past the contract's furniture budget.

The fixtures build content by shape, not by measured row count, so they stay
true when a type step or a leading changes.
"""

from __future__ import annotations

import dataclasses
import uuid

import pytest

from app.composition.layout import (
    MASTHEAD_ROWS,
    Block,
    BlockItem,
    PageGeometry,
    Section,
    place,
)
from app.composition.page_contract import EDITION_PAGES_MAX
from app.composition.plan import _place_once
from app.composition.typography import TypeSpec
from app.core.errors import AppError

SPEC = TypeSpec()
GEOM = PageGeometry()
PAGE_ROWS = GEOM.rows_per_page(SPEC.leading_px)
FIRST_PAGE_ROWS = GEOM.page_rows(SPEC.leading_px, masthead=True)

WORDS = ["harbour", "council", "budget", "transit", "report", "residents"]


def _text(words: int) -> str:
    return " ".join(WORDS[i % len(WORDS)] for i in range(words))


def _story(*paragraphs: int, furniture: bool = True, plate: bool = False) -> BlockItem:
    """A story whose body is one paragraph per argument."""
    body = tuple({"kind": "paragraph", "text": _text(n)} for n in paragraphs)
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="\n".join(block["text"] for block in body),
        blocks=body,
        title="Harbour board approves the new transit plan" if furniture else None,
        summary="The council voted to fund the crossing after a long debate" if furniture else None,
        byline="A Reporter" if furniture else None,
        image_url="https://cdn.example/2026/10/lead-pic.jpg" if plate else None,
        source="The Wire",
    )


def _distinct(parts: tuple[int, ...] = (30, 25, 25), **kwargs: object) -> BlockItem:
    item = _story(*parts, **kwargs)  # type: ignore[arg-type]
    return dataclasses.replace(item, item_version_id=uuid.uuid4())


def _pages(plan) -> list[str]:  # type: ignore[no-untyped-def]
    seen: list[str] = []
    for placement in plan.placements:
        if placement.page not in seen:
            seen.append(placement.page)
    return seen


def _cells(plan) -> dict[tuple[str, int, int], int]:  # type: ignore[no-untyped-def]
    cells: dict[tuple[str, int, int], int] = {}
    for placement in plan.placements:
        key = (placement.page, placement.row, placement.col)
        cells[key] = cells.get(key, 0) + 1
    return cells


def _cut_codes(plan) -> set[str]:  # type: ignore[no-untyped-def]
    return {cut.code for cut in getattr(plan, "cuts", ())}


# --- A. the front page ------------------------------------------------------


@pytest.mark.parametrize("words", [20, 40, 60, 80, 100, 120, 140, 160])
def test_the_paper_starts_on_page_one_with_its_masthead(words: int) -> None:
    """A lead of any opening-paragraph length still prints on A1."""
    lead = _story(words, 40, 40, plate=True)
    plan = place(
        sections=[
            Section(
                key="front",
                pages=1,
                blocks=(Block(key="lead", items=(lead,), style="lead"),),
            )
        ],
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
    )

    assert _pages(plan)[0] == "A1", "the paper must start on its first page"
    first_page = [p for p in plan.placements if p.page == "A1"]
    assert min(placement.row for placement in first_page) >= MASTHEAD_ROWS, (
        "the first page must reserve the nameplate"
    )


def test_page_refs_are_contiguous_from_a1() -> None:
    """No page number is spent on a page that prints nothing."""
    sections = [
        Section(
            key=f"s{index}",
            pages=1,
            blocks=(Block(key=f"s{index}b", items=(_story(30, 30),)),),
        )
        for index in range(4)
    ]
    plan = place(
        sections=sections,
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns] for _ in sections],
        masthead=True,
    )

    refs = _pages(plan)
    assert refs[0] == "A1"
    assert len(refs) == len(set(refs))
    assert plan.page_count == len(refs)
    by_letter: dict[str, list[int]] = {}
    for ref in refs:
        by_letter.setdefault(ref[0], []).append(int(ref[1:]))
    for letter, numbers in by_letter.items():
        assert sorted(numbers) == list(range(1, len(numbers) + 1)), (
            f"section {letter} prints pages {sorted(numbers)}, not 1..n"
        )


def test_each_nonempty_section_starts_on_a_fresh_page() -> None:
    sections = [
        Section(key="news", pages=1, blocks=(Block(key="news_block", items=(_story(15),)),)),
        Section(key="sport", pages=1, blocks=(Block(key="sport_block", items=(_story(15),)),)),
    ]
    plan = place(
        sections=sections,
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns], [GEOM.columns]],
        masthead=True,
    )
    pages = {
        key: {placement.page for placement in plan.placements if placement.section_key == key}
        for key in ("news", "sport")
    }
    assert pages["news"] and pages["sport"]
    assert pages["news"].isdisjoint(pages["sport"])


def test_story_continuation_finishes_before_the_next_section() -> None:
    long_story = _story(*([100] * 16))
    next_story = _story(15)
    sections = [
        Section(key="news", pages=1, blocks=(Block(key="lead", items=(long_story,)),)),
        Section(key="sport", pages=1, blocks=(Block(key="sport", items=(next_story,)),)),
    ]
    plan = place(
        sections=sections,
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns], [GEOM.columns]],
        masthead=True,
    )
    news = [placement for placement in plan.placements if placement.section_key == "news"]
    sport = [placement for placement in plan.placements if placement.section_key == "sport"]
    assert len(news) > 1
    assert sport and all(placement.page != sport[0].page for placement in news)
    assert max(plan.placements.index(placement) for placement in news) < plan.placements.index(
        sport[0]
    )
    assert not plan.cuts


def test_media_grid_opens_on_a_fresh_section_page() -> None:
    sections = [
        Section(key="news", pages=1, blocks=(Block(key="news", items=(_story(15),)),)),
        Section(
            key="watch", pages=1, blocks=(Block(key="videos", items=(_story(15),), media="video"),)
        ),
    ]
    plan = place(
        sections=sections,
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns], [GEOM.columns]],
        masthead=True,
    )
    assert {
        placement.page for placement in plan.placements if placement.section_key == "watch"
    } == {"B1"}


def test_quiet_section_does_not_spend_an_opening_page() -> None:
    sections = [
        Section(key="news", pages=1, blocks=(Block(key="news", items=(_story(15),)),)),
        Section(key="quiet", pages=1, blocks=(Block(key="empty", items=()),)),
        Section(key="quiet2", pages=1, blocks=(Block(key="empty2", items=()),)),
        Section(key="sport", pages=1, blocks=(Block(key="sport", items=(_story(15),)),)),
    ]
    plan = place(
        sections=sections,
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]] * 4,
        masthead=True,
    )
    assert _pages(plan) == ["A1", "B1"]
    assert plan.page_count == 2
    assert [(note.page, note.row) for note in plan.notes] == [("B1", 2), ("B1", 3)]


# --- B/C. the ceiling -------------------------------------------------------


def _full_paper(count: int = 40) -> list[Section]:
    """A paper whose one block holds more stories than the ceiling allows.

    Short stories in explicit, parameter-independent numbers: callers pin the
    ceiling to 2 via the `page_ceiling` fixture and pass a count that
    overflows it, without page-long stories that would be cut at the
    front page before ever reaching it. (The old `EDITION_PAGES_MAX * 4
    + 16` default — 416 items at the current default — is gone: it sized
    material to a Settings default that has already moved once, 24 -> 100.)
    """
    items = tuple(_distinct() for _ in range(count))
    return [Section(key="wire", pages=None, blocks=(Block(key="all", items=items),))]


def test_page_ceiling_fails_instead_of_returning_a_partial_paper(page_ceiling) -> None:
    page_ceiling(2)
    with pytest.raises(AppError) as error:
        place(
            sections=_full_paper(40),
            geometry=GEOM,
            type_spec=SPEC,
            spans=[[GEOM.columns]],
            masthead=True,
        )
    assert error.value.code == "edition_page_limit"


def test_the_ceiling_cuts_instead_of_stacking_placements(page_ceiling) -> None:
    """At the ceiling the next item is cut, never drawn over the last page."""
    page_ceiling(2)
    plan = _place_once(
        sections=_full_paper(40),
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
        timezone=None,
        overflow=False,
        inside_rows=0,
    )

    assert plan.page_count <= 2
    assert len(_pages(plan)) <= 2
    stacked = {cell: n for cell, n in _cells(plan).items() if n > 1}
    assert not stacked, f"two placements share a cell: {stacked}"


def test_an_overflowing_item_is_cut_moved_for_space(page_ceiling) -> None:
    """`cut_moved_for_space` is the overflow code, and it names the block."""
    page_ceiling(2)
    plan = _place_once(
        sections=_full_paper(40),
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
        timezone=None,
        overflow=False,
        inside_rows=0,
    )

    assert plan.dropped, "the ceiling must cut something"
    assert "cut_moved_for_space" in _cut_codes(plan)
    moved = [cut for cut in plan.cuts if cut.code == "cut_moved_for_space"]
    assert all(cut.params.get("block") == "all" for cut in moved)
    assert {cut.item_version_id for cut in moved} >= set(plan.dropped)


def test_a_tail_lost_at_the_ceiling_says_so() -> None:
    """A story whose tail finds no page is marked truncated, not lost."""
    tall = None
    for words in range(40, 400):
        candidate = _story(words)
        if sum(_rows_hint(candidate)) >= PAGE_ROWS - 5:
            tall = candidate
            break
    assert tall is not None

    fillers = tuple(
        dataclasses.replace(tall, item_version_id=uuid.uuid4())
        for _ in range(EDITION_PAGES_MAX - 1)
    )
    long_story = _story(30, 40, 40, 40)
    plan = place(
        sections=[
            Section(
                key="wire",
                pages=None,
                blocks=(Block(key="all", items=(*fillers, long_story)),),
            )
        ],
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
    )

    mine = [p for p in plan.placements if p.item_version_id == long_story.item_version_id]
    assert mine, "the story printed at least one part"
    printed = {p.block_end for p in mine}
    if max(printed) < len(long_story.blocks) - 1:
        assert any(p.display.get("truncated") for p in mine), (
            "a story cut for space must say so on the page"
        )


def _rows_hint(item: BlockItem) -> tuple[int, ...]:
    """Rows per body block, from the composer's own measurer."""
    from app.composition.layout import rows_of

    return rows_of(item, GEOM.columns, GEOM, SPEC)


# --- D. furniture on a shared sheet ----------------------------------------


@pytest.mark.parametrize("sections", [2, 3, 4, 5])
def test_a_section_below_another_keeps_the_furniture_budget(sections: int) -> None:
    """Every page's first placement sits inside the furniture allowance."""
    built = [
        Section(
            key=f"s{index}",
            pages=1,
            blocks=(
                Block(
                    key=f"s{index}b0",
                    items=(_story(20, 20),),
                    style="brief" if index % 2 else None,
                ),
                Block(
                    key=f"s{index}b1",
                    items=(_story(30, 30),),
                    style="brief" if index % 2 else None,
                ),
            ),
        )
        for index in range(sections)
    ]
    plan = place(
        sections=built,
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns, GEOM.columns] for _ in built],
        masthead=True,
    )

    for page in _pages(plan):
        head = min(placement.row for placement in plan.placements if placement.page == page)
        allowance = 9 if page == "A1" else 3
        assert head <= allowance, f"{page} starts at row {head}, past {allowance}"
    assert FIRST_PAGE_ROWS < PAGE_ROWS


# --- E. a section's pages are a budget -------------------------------------
#
# `Section.pages` is authored (schema 3) and the walk used to ignore it: a
# greedy section took pages from the ones after it, and only the paper's
# ceiling stopped it. The budget is now a cap the section honours by shedding
# its weakest items — the last block first, then the last item in it — and the
# section's opening item is never shed, so a lead that needs a continuation
# page still prints (docs/composer-design.md §9).


def _pages_of(plan, key: str) -> list[str]:  # type: ignore[no-untyped-def]
    return sorted({placement.page for placement in plan.placements if placement.section_key == key})


def _shed(plan) -> set[uuid.UUID]:  # type: ignore[no-untyped-def]
    return {
        cut.item_version_id
        for cut in getattr(plan, "cuts", ())
        if cut.code == "cut_moved_for_space" and cut.params.get("reason") == "budget"
    }


def test_a_section_honours_the_pages_it_was_given() -> None:
    """A one-page section prints one page and names the rest as cut for space."""
    items = tuple(_distinct() for _ in range(8))
    plan = place(
        sections=[Section(key="culture", pages=1, blocks=(Block(key="all", items=items),))],
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
    )

    assert len(_pages_of(plan, "culture")) == 1, "the section must not grow past its budget"
    assert plan.dropped, "the rest of the section is cut, not printed"
    assert _shed(plan) == set(plan.dropped), "every dropped item says it lost its page"
    assert all(
        cut.params.get("block") == "all" and cut.params.get("section") == "culture"
        for cut in plan.cuts
        if cut.item_version_id in _shed(plan)
    )


def test_the_last_block_sheds_before_the_first() -> None:
    """Order is the only priority lever: the lowest block gives way first."""
    lead = tuple(_distinct() for _ in range(2))
    tail = tuple(_distinct() for _ in range(2))
    plan = place(
        sections=[
            Section(
                key="front",
                pages=1,
                blocks=(Block(key="lead", items=lead), Block(key="tail", items=tail)),
            )
        ],
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns, GEOM.columns]],
        masthead=True,
    )

    shed = _shed(plan)
    assert shed, "a two-block section on one page sheds something"
    assert shed & {item.item_version_id for item in tail}, "the lower block sheds"
    assert lead[0].item_version_id not in shed, "the section's opening item is safe"
    assert not any(
        cut.params.get("block") == "lead" and cut.item_version_id == lead[0].item_version_id
        for cut in plan.cuts
    )


def test_a_section_never_sheds_the_story_that_opens_it() -> None:
    """A lead that needs a continuation page keeps it; the rest gives way."""
    lead = _story(60, 60, 60)
    others = tuple(_distinct() for _ in range(4))
    plan = place(
        sections=[
            Section(key="front", pages=1, blocks=(Block(key="lead", items=(lead, *others)),))
        ],
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
    )

    printed = [p for p in plan.placements if p.item_version_id == lead.item_version_id]
    assert printed, "the paper's opening story prints"
    assert {item.item_version_id for item in others} <= _shed(plan), (
        "the items after the lead are what gave way"
    )
    assert lead.item_version_id not in plan.dropped


def test_a_dynamic_section_grows_with_its_content() -> None:
    """`pages: null` is the last section's promise: no budget, ceiling only."""
    items = tuple(_distinct() for _ in range(6))
    plan = place(
        sections=[Section(key="wire", pages=None, blocks=(Block(key="all", items=items),))],
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
    )

    assert len(_pages_of(plan, "wire")) > 1, "a dynamic section spends the pages it needs"
    assert not plan.dropped


def test_a_greedy_section_does_not_take_the_next_section_s_page() -> None:
    """The budget stops an early section from starving the one after it."""
    news = tuple(_distinct() for _ in range(6))
    sport = _distinct()
    plan = place(
        sections=[
            Section(key="news", pages=1, blocks=(Block(key="news", items=news),)),
            Section(key="sport", pages=1, blocks=(Block(key="sport", items=(sport,)),)),
        ],
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns], [GEOM.columns]],
        masthead=True,
    )

    assert len(_pages_of(plan, "news")) == 1
    assert [p for p in plan.placements if p.section_key == "sport"], "sport still prints"
    assert sport.item_version_id not in plan.dropped
