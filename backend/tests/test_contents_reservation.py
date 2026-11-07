"""A Contents block reserves its rows, so its entries cannot move the paper.

ADR-0053. The pointer rows are a layout fact: the same section prints at the same
rows whether its Contents block holds one entry or fills every slot. Without
this, Contents and placement form a loop, because the block's height decides
which stories print and the printed stories decide the block's entries.
"""

from __future__ import annotations

import uuid

from app.composition.arrange import Block, BlockSpec
from app.composition.contents import reserve
from app.composition.facets import facets_of
from app.composition.layout import BlockItem, LayoutPlan, PageGeometry, Section, place
from app.composition.typography import TypeSpec

TALL_TEXT = "harbour " * 250


def _story(title: str, text: str = "") -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text=text,
        title=title,
        item_type="story",
        facets=facets_of("story", title, {}),
    )


def _layout(entries: tuple[BlockItem, ...], reserved: int | None) -> LayoutPlan:
    """One section: a Contents block, then a story that must not move."""
    news = _story("News", TALL_TEXT)
    return place(
        sections=[
            Section(
                "front",
                (
                    Block("inside", entries, look="contents", reserved_rows=reserved),
                    Block("news", (news,), style="story"),
                ),
            )
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12, 12]],
        masthead=True,
    )


def _news_rows(plan: LayoutPlan) -> list[tuple[str, int]]:
    return [
        (placement.page, placement.row)
        for placement in plan.placements
        if placement.block_key == "news"
    ]


def _pointer_rows(plan: LayoutPlan) -> int:
    return sum(
        placement.row_span for placement in plan.placements if placement.block_key == "inside"
    )


def test_one_entry_and_a_full_block_print_the_story_at_the_same_rows() -> None:
    one = (_story("Short"),)
    many = tuple(_story(f"Short {index}") for index in range(3))

    assert _news_rows(_layout(one, 6)) == _news_rows(_layout(many, 6))


def test_a_long_title_does_not_grow_the_block_past_its_reservation() -> None:
    short = (_story("Short"),)
    mixed = (_story("Short"), _story("A much longer headline that wraps", TALL_TEXT))

    reserved = _news_rows(_layout(short, 6))
    assert reserved == _news_rows(_layout(mixed, 6))


def test_without_a_reservation_the_entries_still_decide_the_height() -> None:
    """The old behavior, kept explicit: `None` means "the measure decides"."""
    one = (_story("Short"),)
    mixed = (_story("Short"), _story("A much longer headline that wraps"))

    assert _pointer_rows(_layout(one, None)) < _pointer_rows(_layout(mixed, None))


def test_the_reservation_is_the_cap_times_the_two_line_pointer() -> None:
    section = Section(
        "front",
        (
            Block("inside", (), look="contents", from_sections=("later",)),
            Block("news", ()),
        ),
    )
    specs = {
        "inside": BlockSpec(key="inside", look="contents", max_items=3, from_sections=("later",)),
        "news": BlockSpec(key="news"),
    }
    reserved = reserve(
        [section],
        specs={"front": tuple(specs.values())},
        matched={"later": {uuid.uuid4()}},
    )
    contents = reserved[0].blocks[0]

    assert contents.reserved_rows == 6


def test_the_reservation_collapses_when_no_named_section_matched_anything() -> None:
    """A section that matched nothing can never print or catch a hand-back."""
    section = Section(
        "front",
        (Block("inside", (), look="contents", from_sections=("later",)),),
    )
    specs = (BlockSpec(key="inside", look="contents", max_items=4, from_sections=("later",)),)

    reserved = reserve([section], specs={"front": specs}, matched={"later": set()})

    assert reserved[0].blocks[0].reserved_rows == 0


def test_a_zero_cap_reserves_nothing() -> None:
    section = Section(
        "front",
        (Block("inside", (), look="contents", from_sections=("later",)),),
    )
    specs = (BlockSpec(key="inside", look="contents", max_items=0, from_sections=("later",)),)

    reserved = reserve([section], specs={"front": specs}, matched={"later": {uuid.uuid4()}})

    assert reserved[0].blocks[0].reserved_rows == 0
