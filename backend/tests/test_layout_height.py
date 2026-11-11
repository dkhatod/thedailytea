"""A block's height is a share of the page (ADR-0044; TASK-DK0113).

Four values, closed set: `auto` (absent), `quarter`, `half`, `page`. The
composer turns the share into whole rows of the page it lands on and spends them
on whole entries. A cut remainder says `reason: "height"`, and a height never
empties a block or shortens a story.
"""

from __future__ import annotations

import copy
import uuid

import pytest

from app.composition.layout import (
    HEIGHTS,
    Block,
    BlockItem,
    PageGeometry,
    Section,
    blocks_of,
    height_rows,
    place,
    solve,
)
from app.composition.typography import TypeSpec
from app.core.papers import DEFAULT_LAYOUT
from app.services.layouts import InvalidLayoutError, validate_layout

SPEC = TypeSpec()
GEOMETRY = PageGeometry()


def _layout(**block: object) -> dict:
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][0]["blocks"][0].update(block)
    return layout


def _errors(layout: object) -> list[dict[str, str]]:
    with pytest.raises(InvalidLayoutError) as caught:
        validate_layout(layout)
    return caught.value.errors


# --- Save-time validation --------------------------------------------------


@pytest.mark.parametrize("height", sorted(HEIGHTS))
def test_every_height_is_accepted_on_save(height: str) -> None:
    validate_layout(_layout(height=height))


@pytest.mark.parametrize(
    ("block", "field"),
    [({"height": "tallish"}, "sections[0].blocks[0].height")],
)
def test_an_unknown_height_is_refused_naming_its_field(
    block: dict[str, object], field: str
) -> None:
    assert _errors(_layout(**block)) == [{"field": field, "code": "bad_value"}]


def test_a_height_that_is_not_a_name_is_refused() -> None:
    assert _errors(_layout(height=2)) == [
        {"field": "sections[0].blocks[0].height", "code": "type"}
    ]


def test_a_legacy_block_without_a_height_still_saves() -> None:
    validate_layout(DEFAULT_LAYOUT)


# --- What the composer reads ----------------------------------------------


def test_blocks_of_reads_the_height() -> None:
    section = {"key": "s", "title": "S", "blocks": [{"key": "b", "height": "half"}]}
    (block,) = blocks_of(section, 3)
    assert block.height == "half"


def test_blocks_of_ignores_a_height_it_does_not_know() -> None:
    section = {"key": "s", "title": "S", "blocks": [{"key": "b", "height": "tallish"}]}
    (block,) = blocks_of(section, 3)
    assert block.height is None


# --- The share, in rows ----------------------------------------------------


def test_automatic_asks_for_no_rows() -> None:
    assert height_rows(None, 40) is None
    assert height_rows("auto", 40) is None


@pytest.mark.parametrize(("height", "rows"), [("quarter", 10), ("half", 20), ("page", 40)])
def test_each_height_names_its_rows(height: str, rows: int) -> None:
    assert height_rows(height, 40) == rows


def test_a_quarter_of_a_short_page_still_prints_one_row() -> None:
    assert height_rows("quarter", 3) == 1


# --- The composer spends the budget --------------------------------------


def _text(words: int = 20) -> str:
    return " ".join(["word"] * words)


def _item(words: int = 20, item_type: str = "article") -> BlockItem:
    return BlockItem(item_version_id=uuid.uuid4(), text=_text(words), item_type=item_type)


def _solve(*blocks: Block, pages: int | None = 1):  # type: ignore[no-untyped-def]
    return solve(
        sections=[Section(key="front", pages=pages, blocks=blocks)],
        geometry=GEOMETRY,
        type_spec=SPEC,
        masthead=False,
    )


def _height_cuts(plan) -> list[str]:  # type: ignore[no-untyped-def]
    return [
        str(cut.params.get("reason"))
        for cut in plan.cuts
        if cut.params.get("reason") == "height"
    ]


def _line_items(count: int) -> tuple[BlockItem, ...]:
    return tuple(_item(10, "podcast") for _ in range(count))


def _sized(height: str | None, count: int = 10):  # type: ignore[no-untyped-def]
    """A lead, then the sized list: a paper's first block is always its lead."""
    return _solve(
        Block(key="lead", items=(_item(80),), style="lead"),
        Block(key="index", items=_line_items(count), look="line", height=height),
    )


def _indexed(plan):  # type: ignore[no-untyped-def]
    return [placement for placement in plan.placements if placement.block_key == "index"]


def test_a_sized_list_stops_at_its_share_and_says_why() -> None:
    """Ten headline entries at a quarter of a page: what fits prints, the rest cuts."""
    plan = _sized("quarter")
    rows = height_rows("quarter", GEOMETRY.rows_per_page(SPEC.leading_px))
    assert rows is not None
    printed = sum(placement.row_span for placement in _indexed(plan))
    assert 0 < printed <= rows
    assert len(_height_cuts(plan)) == 10 - len(_indexed(plan))


def test_a_whole_page_height_prints_more_than_a_quarter() -> None:
    quarter = _sized("quarter", count=20)
    page = _sized("page", count=20)
    assert len(_indexed(page)) > len(_indexed(quarter))


def test_a_sized_block_never_empties() -> None:
    """An entry taller than the whole budget still prints: a height shrinks, not erases."""
    plan = _sized("quarter", count=1)
    assert len(_indexed(plan)) == 1
    assert _height_cuts(plan) == []


def test_automatic_still_prints_every_entry() -> None:
    free = _sized(None, count=6)
    assert len(_indexed(free)) == 6
    assert _height_cuts(free) == []


def test_a_story_ignores_a_height() -> None:
    """A story finishes (ADR-0019): a height on one must not cut it."""
    plan = _solve(Block(key="lead", items=(_item(400),), style="lead", height="quarter"))
    assert plan.placements
    assert _height_cuts(plan) == []


def test_a_sized_tile_grid_stops_at_its_share() -> None:
    covers = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="a headline that is long enough to measure " * 3,
            item_type="video",
            image_url="https://example.invalid/cover.jpg",
        )
        for _ in range(9)
    )
    plan = place(
        sections=[
            Section(
                key="front",
                blocks=(
                    Block(key="lead", items=(_item(80),), style="lead"),
                    Block(key="covers", items=covers, look="tile", height="quarter"),
                ),
            )
        ],
        geometry=GEOMETRY,
        type_spec=SPEC,
        spans=[[12, 12]],
        masthead=False,
    )
    printed = [placement for placement in plan.placements if placement.block_key == "covers"]
    assert 0 < len(printed) < 9
    assert len(_height_cuts(plan)) == 9 - len(printed)


def test_place_keeps_the_budget_too() -> None:
    """The budget lives in the walk, so the grid mechanics honour it as well."""
    plan = place(
        sections=[
            Section(
                key="front",
                blocks=(
                    Block(key="lead", items=(_item(80),), style="lead"),
                    Block(key="index", items=_line_items(8), look="line", height="quarter"),
                ),
            )
        ],
        geometry=GEOMETRY,
        type_spec=SPEC,
        spans=[[12, 12]],
        masthead=False,
    )
    rows = height_rows("quarter", GEOMETRY.rows_per_page(SPEC.leading_px))
    assert rows is not None
    assert sum(placement.row_span for placement in _indexed(plan)) <= rows
