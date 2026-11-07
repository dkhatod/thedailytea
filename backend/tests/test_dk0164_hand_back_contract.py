"""What the solver already does with a story an earlier section gave up.

Settled contract (owner, 2026-11-07):

1. Only a **space** cut is recoverable. Cap, seen, duplicate, claimed and
   ceiling cuts are not.
2. The handed-back item **spends the later section's own budget**.
3. A refused hand-back leaves the original cut **attributed to the section that
   gave the story up**, and the item is not printed.
4. Each item is offered at most once per section: bounded, deterministic.

These three cases run at the plan level, with no database, so the geometry is
pinned and the whole file is fast. Together they locate the defect precisely:
`place()` already prints a shed story in a later section that has room, so **the
solver is not the obstacle**. The obstacle is upstream, where a claim removes the
item from the later section's candidates before the solve. See the handoff.
"""

from __future__ import annotations

import uuid

from app.composition.arrange import Cut, LayoutPlan
from app.composition.facets import facets_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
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


def _layout(later_pages: int | None, tall: BlockItem, small: BlockItem) -> LayoutPlan:
    """The front page offers both stories; `later` lists the tall one too."""
    return place(
        sections=[
            Section(
                "front",
                (Block("stories", (tall, small), style="story"),),
                pages=1,
            ),
            Section(
                "later",
                (Block("stories", (small, tall), style="story"),),
                pages=later_pages,
            ),
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12], [12]],
        masthead=True,
    )


def _printed(plan: LayoutPlan, tall: BlockItem) -> list[tuple[str, object]]:
    return [
        (placement.section_key, placement.page)
        for placement in plan.placements
        if placement.item_version_id == tall.item_version_id
    ]


def _reason_of(cut: Cut) -> tuple[str | None, str | None]:
    section = cut.params.get("section")
    reason = cut.params.get("reason")
    return (
        section if isinstance(section, str) else None,
        reason if isinstance(reason, str) else None,
    )


def test_the_front_page_sheds_the_tall_story() -> None:
    """The starting condition: the front page cannot print both stories."""
    tall, small = _story("Big", TALL_TEXT), _story("Small", "one line " * 20)
    plan = _layout(1, tall, small)

    front_cuts = [
        _reason_of(cut) for cut in plan.cuts if cut.item_version_id == tall.item_version_id
    ]

    assert _printed(plan, tall) == []
    assert ("front", "front_page") in front_cuts


def test_a_later_section_with_room_prints_the_shed_story_once() -> None:
    """Rule 2 with room: the solver already reaches the hand-back target.

    This is why the defect is not in `place()`: given the item, the solver
    prints it in the later section. Nothing here needs to change.
    """
    tall, small = _story("Big", TALL_TEXT), _story("Small", "one line " * 20)
    plan = _layout(None, tall, small)

    assert len(_printed(plan, tall)) == 1
    assert _printed(plan, tall)[0][0] == "later"


def test_a_later_section_without_room_refuses_and_the_cut_is_truthful() -> None:
    """Rule 2 without room: the budget refusal names the section that tried.

    The front-page cut survives, so a reader who asks why the story is missing
    is told the front page gave it up, and the budget refusal names `later`.
    """
    tall, small = _story("Big", TALL_TEXT), _story("Small", "one line " * 20)
    plan = _layout(1, tall, small)

    reasons = [_reason_of(cut) for cut in plan.cuts if cut.item_version_id == tall.item_version_id]

    assert _printed(plan, tall) == []
    assert ("front", "front_page") in reasons
    assert ("later", "budget") in reasons
