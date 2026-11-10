"""A contents block points at what the paper prints later (ADR-0045).

The block's entries are pointers to stories the named sections print **in
full**, so the page letter must be the solved page, not a guess. These tests
read the plan the composer really produces, and the save path the reader
really hits.
"""

from __future__ import annotations

import copy
import uuid

import pytest

from app.composition.arrange import BlockSpec, blocks_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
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


def test_a_contents_block_that_names_a_later_section_saves() -> None:
    validate_layout(_layout(look="contents", **{"from": ["latest"], "tags": ["tech"]}))


def test_a_contents_block_without_a_target_is_refused() -> None:
    """A contents block with no source prints an empty band: a bug to the reader."""
    assert _errors(_layout(look="contents")) == [
        {"field": "sections[0].blocks[0].from", "code": "required"}
    ]


def test_a_target_that_is_not_a_section_is_refused_naming_its_index() -> None:
    errors = _errors(_layout(look="contents", **{"from": ["latest", "nowhere"]}))
    assert errors == [{"field": "sections[0].blocks[0].from[1]", "code": "bad_value"}]


def test_a_target_that_prints_earlier_is_refused() -> None:
    """A pointer names a page the reader has not turned to yet (ADR-0045 §2)."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    # The second section points back at the first.
    later = layout["sections"][1]
    later["blocks"] = [{"key": "inside", "look": "contents", "from": ["front"]}]
    errors = _errors(layout)
    assert {"field": "sections[1].blocks[0].from[0]", "code": "bad_value"} in errors


def test_the_archive_flag_is_refused_on_a_contents_block() -> None:
    """A pointer names a story another section prints: it has no items to fill."""
    errors = _errors(_layout(look="contents", **{"from": ["latest"], "allow_archive": True}))
    assert errors == [{"field": "sections[0].blocks[0].allow_archive", "code": "bad_value"}]


def test_the_archive_flag_as_false_still_saves_on_a_contents_block() -> None:
    """Papers saved before the rule carry the key as `false` on every block."""
    validate_layout(_layout(look="contents", **{"from": ["latest"], "allow_archive": False}))


def test_tags_are_refused_on_a_block_that_is_not_contents() -> None:
    """Two selection rules for one block is the drift this repository pays for."""
    errors = _errors(_layout(look="line", tags=["tech"]))
    assert errors == [{"field": "sections[0].blocks[0].tags", "code": "bad_value"}]


def test_from_is_refused_on_a_block_that_is_not_contents() -> None:
    errors = _errors(_layout(look="story", **{"from": ["latest"]}))
    assert errors == [{"field": "sections[0].blocks[0].from", "code": "bad_value"}]


# --- What the composer reads ----------------------------------------------


def test_blocks_of_reads_the_targets_in_order() -> None:
    section = {
        "key": "s",
        "title": "S",
        "blocks": [{"key": "b", "look": "contents", "from": ["b", "a", "b"], "tags": ["Tech"]}],
    }
    (block,) = blocks_of(section, 3)
    assert block.from_sections == ("b", "a")
    assert block.tags == ("Tech",)


def test_a_stale_layout_with_a_bad_target_still_composes() -> None:
    """The save path refuses it; the composer must not raise on an old row."""
    section = {"key": "s", "title": "S", "blocks": [{"key": "b", "from": "latest"}]}
    (block,) = blocks_of(section, 3)
    assert block.from_sections == ()


# --- The page letter, from the solved paper -------------------------------


def _item(title: str, words: int = 20) -> BlockItem:
    text = " ".join(["word"] * words)
    return BlockItem(
        item_version_id=uuid.uuid4(),
        title=title,
        text=text,
        blocks=({"kind": "paragraph", "text": text},),
        facets=None,  # type: ignore[arg-type]
        item_type="article",
    )


def _solve(*sections: Section):  # type: ignore[no-untyped-def]
    return place(
        sections=sections,
        geometry=GEOMETRY,
        type_spec=SPEC,
        spans=[[12] + [12] * (len(section.blocks) - 1) for section in sections],
        masthead=True,
    )


def _pointers(plan) -> list[tuple[str, str]]:  # type: ignore[no-untyped-def]
    return [
        (str(placement.display.get("pointer")), str(placement.display.get("look")))
        for placement in plan.placements
        if placement.display.get("look") == "contents"
    ]


def test_a_contents_line_names_the_page_its_story_prints_on() -> None:
    story = _item("A local model beats a frontier lab", words=200)
    plan = _solve(
        Section(
            key="front",
            pages=1,
            blocks=(
                Block(key="lead", items=(_item("Lead", words=60),), style="lead"),
                Block(key="inside", items=(story,), look="contents"),
            ),
        ),
        Section(key="latest", pages=2, blocks=(Block(key="main", items=(story,), look="story"),)),
    )
    pointers = _pointers(plan)
    assert len(pointers) == 1
    letter, look = pointers[0]
    assert look == "contents"
    # The letter is the page the story really prints on, taken from the plan.
    full = next(one for one in plan.placements if one.section_key == "latest")
    assert letter == full.page
    assert letter in {one.page for one in plan.placements}


def test_a_pointer_whose_story_never_printed_is_not_drawn() -> None:
    """No page to name, no pointer: a named page that has nothing on it is a lie."""
    story = _item("Cut for space", words=4000)
    plan = _solve(
        Section(
            key="front",
            pages=1,
            blocks=(
                Block(key="lead", items=(_item("Lead", words=60),), style="lead"),
                Block(key="inside", items=(story,), look="contents"),
            ),
        ),
        Section(key="latest", pages=1, blocks=(Block(key="main", items=(story,), look="story"),)),
    )
    assert _pointers(plan) == []


def test_a_pointer_that_would_name_the_page_it_prints_on_is_not_drawn() -> None:
    """A pointer names a page the reader has not turned to yet (ADR-0045 §2).

    The block stands after the story, on the story's own page. The reader can
    see it, so the row is a lie by redundancy: it is not drawn, and the block
    writes no cut row.
    """
    story = _item("A local model beats a frontier lab", words=60)
    plan = _solve(
        Section(
            key="front",
            pages=1,
            blocks=(
                Block(key="lead", items=(_item("Lead", words=60),), style="lead"),
                Block(key="main", items=(story,), look="story"),
                Block(key="inside", items=(story,), look="contents"),
            ),
        )
    )
    assert _pointers(plan) == []
    assert plan.cuts == ()


def test_a_pointer_names_the_next_page_of_its_own_section() -> None:
    """A section that spans two pages can point at its own second page."""
    story = _item("A local model beats a frontier lab", words=400)
    plan = _solve(
        Section(
            key="front",
            pages=2,
            blocks=(
                Block(key="lead", items=(_item("Lead", words=60),), style="lead"),
                Block(key="inside", items=(story,), look="contents"),
                Block(key="main", items=(story,), look="story"),
            ),
        )
    )
    entry = next(one for one in plan.placements if one.block_key == "inside")
    assert entry.page == "A1"
    assert entry.display.get("pointer") == "A2"


def test_the_pointers_name_pages_in_print_order() -> None:
    """Two targets in authored order print B1 then C1, never a descending list."""
    late = _item("Council approves the night bus", words=60)
    back = _item("The harbour at low tide", words=60)
    plan = _solve(
        Section(
            key="front",
            pages=1,
            blocks=(
                Block(key="lead", items=(_item("Lead", words=60),), style="lead"),
                Block(key="inside", items=(late, back), look="contents"),
            ),
        ),
        Section(key="late", pages=1, blocks=(Block(key="main", items=(late,), look="story"),)),
        Section(key="back", pages=1, blocks=(Block(key="main", items=(back,), look="story"),)),
    )
    letters = [letter for letter, _look in _pointers(plan)]
    assert letters == ["B1", "C1"]


def test_a_dropped_pointer_does_not_move_a_story() -> None:
    """The same-page drop leaves every story's page, block and row alone.

    This is the invariant `refresh` compares (`contents.story_rows`): a pointer
    may never cost a story its place, and the rows it reserved stay spare.
    """
    story = _item("A local model beats a frontier lab", words=60)
    lead = _item("Lead", words=60)

    def rows(*blocks: Block) -> list[tuple[str, int]]:
        plan = _solve(Section(key="front", pages=1, blocks=blocks))
        return [(one.page, one.row) for one in plan.placements if one.block_key == "main"]

    pointed = rows(
        Block(key="lead", items=(lead,), style="lead"),
        Block(key="main", items=(story,), look="story"),
        Block(key="inside", items=(story,), look="contents"),
    )
    absent = rows(
        Block(key="lead", items=(lead,), style="lead"),
        Block(key="main", items=(story,), look="story"),
    )
    assert pointed == absent


def test_a_contents_line_is_measured_as_a_headline_only() -> None:
    """Two headline lines at most, whatever the story's body is (contract §3.5)."""
    story = _item("x", words=400)
    plan = _solve(
        Section(
            key="latest",
            pages=3,
            blocks=(Block(key="main", items=(story,), look="story"),),
        ),
        Section(
            key="back",
            pages=1,
            blocks=(Block(key="inside", items=(story,), look="contents"),),
        ),
    )
    entry = next(one for one in plan.placements if one.block_key == "inside")
    assert entry.row_span <= 4
    assert entry.display.get("unit") == "contents"


def test_a_spec_keeps_its_targets_through_the_walk() -> None:
    """The author's order is the order the pointers are tried."""
    spec = BlockSpec(key="inside", look="contents", from_sections=("a", "b"), tags=("tech",))
    assert spec.from_sections == ("a", "b")
    assert spec.tags == ("tech",)
