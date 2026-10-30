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
from app.composition.typography import TypeSpec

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


# --- B/C. the ceiling -------------------------------------------------------


def _full_paper(count: int = EDITION_PAGES_MAX + 16) -> list[Section]:
    """A paper whose one block holds more stories than the ceiling allows."""
    items = tuple(_distinct() for _ in range(count))
    return [Section(key="wire", pages=None, blocks=(Block(key="all", items=items),))]


def test_the_ceiling_cuts_instead_of_stacking_placements() -> None:
    """At the ceiling the next item is cut, never drawn over the last page."""
    plan = place(
        sections=_full_paper(),
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
    )

    assert plan.page_count <= EDITION_PAGES_MAX
    assert len(_pages(plan)) <= EDITION_PAGES_MAX
    stacked = {cell: n for cell, n in _cells(plan).items() if n > 1}
    assert not stacked, f"two placements share a cell: {stacked}"


def test_an_overflowing_item_is_cut_moved_for_space() -> None:
    """`cut_moved_for_space` is the overflow code, and it names the block."""
    plan = place(
        sections=_full_paper(),
        geometry=GEOM,
        type_spec=SPEC,
        spans=[[GEOM.columns]],
        masthead=True,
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
