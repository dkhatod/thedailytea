"""A story longer than a page is continued, not dropped (TASK-DK0019).

The solver measures per body block, so the split point is the last whole block
that fits: no text is lost, none is printed twice.
"""

from __future__ import annotations

import uuid
from itertools import pairwise

from app.composition.layout import Block, BlockItem, PageGeometry, Section, solve
from app.composition.typography import TypeSpec

_PARAGRAPH = "word " * 120


def _story(blocks: int) -> Block:
    parts = tuple(_PARAGRAPH for _ in range(blocks))
    return Block(
        key="lead",
        items=(
            BlockItem(
                item_version_id=uuid.uuid4(),
                text="\n\n".join(parts),
                blocks=parts,
            ),
        ),
    )


def _plan(block_count: int):
    return solve(
        sections=(
            Section(
                key="latest",
                blocks=(_story(block_count),),
                pages=None,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
    )


def test_a_story_taller_than_a_page_is_split_across_pages() -> None:
    plan = _plan(60)

    assert not plan.dropped, "a long story must be continued, not dropped"
    assert len(plan.placements) > 1
    assert plan.page_count > 1


def test_every_part_is_numbered_and_the_blocks_are_contiguous() -> None:
    plan = _plan(60)
    parts = plan.placements

    assert [p.part for p in parts] == list(range(1, len(parts) + 1))
    assert {p.parts for p in parts} == {len(parts)}

    # Blocks are consumed in order, each exactly once, with no gap.
    assert parts[0].block_start == 0
    for previous, following in pairwise(parts):
        assert following.block_start == previous.block_end + 1
        assert following.continued_from_page == previous.page
        assert previous.continues_on_page == following.page
    assert parts[-1].block_end == 59


def test_a_story_that_fits_is_a_single_part() -> None:
    plan = _plan(1)

    assert len(plan.placements) == 1
    assert plan.placements[0].part == 1
    assert plan.placements[0].parts == 1
    assert plan.placements[0].continues_on_page is None
    assert plan.placements[0].continued_from_page is None
