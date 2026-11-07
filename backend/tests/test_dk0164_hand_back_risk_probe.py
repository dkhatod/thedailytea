"""Four probes of the hand-back, each able to falsify a claim we shipped.

`backend/app/services/compose.py::_hand_back` argues that a second solve is safe
because "stage 2 leaves every earlier section's blocks untouched, so their
placements are identical". These probes test the parts of that argument nobody
has exercised.

P1  Does adding an item to a **later** section change the **front page's** own
    placements? `solve()` may re-place the whole paper when the front page yields
    (`_front_page_yielded`), which would let the same story print twice.
P2  Can a hand-back exceed an authored block `max_items`? (service level)
P3  Can a hand-back cost a receiving section the tail of its own story?
P4  answered by reading the walk, not here: an item no page can hold is cut
    `cut_unplaceable`, which the release filter ignores (it requires
    `cut_moved_for_space`). A grid that stalls produces no cut at all and the
    walker can loop; `test_dk0164_attempt_service_probe.py` pins the
    `cut_unplaceable` code, and `test_dk0164_no_fit_probe.py` guards the loop.
"""

from __future__ import annotations

import uuid

from app.composition.arrange import LayoutPlan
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


def _video(channel: str) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="Video",
        item_type="video",
        facets=facets_of("video", "Video", {"channel": channel}),
    )


def _solve(*sections: Section) -> LayoutPlan:
    return place(
        sections=list(sections),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12] * len(section.blocks) for section in sections],
        masthead=True,
    )


def _by_section(plan: LayoutPlan, section_key: str) -> list[uuid.UUID]:
    return [p.item_version_id for p in plan.placements if p.section_key == section_key]


# --- P1: the front page must not change when a later section gains an item ----


def test_p1_adding_an_item_later_cannot_change_the_front_page() -> None:
    tall, small = _story("Big", TALL_TEXT), _story("Small", "one line " * 20)
    front = Section("front", (Block("stories", (tall, small), style="story"),), pages=1)

    without = _solve(
        front,
        Section("later", (Block("stories", (small,), style="story"),), pages=None),
    )
    with_extra = _solve(
        front,
        Section("later", (Block("stories", (small, tall), style="story"),), pages=None),
    )

    # The hand-back argument needs these to be identical. If they differ, stage 2
    # can print an item that stage 1 already dropped on the front page.
    assert _by_section(without, "front") == _by_section(with_extra, "front")


# --- P3: the receiving section keeps its own story whole ---------------------


def test_p3_a_hand_back_cannot_truncate_the_receiving_sections_own_story() -> None:
    tall, small = _story("Big", TALL_TEXT), _story("Small", "one line " * 20)
    own = _story("Own", TALL_TEXT)
    front = Section("front", (Block("stories", (tall, small), style="story"),), pages=1)

    without = _solve(
        front,
        Section("later", (Block("stories", (own,), style="story"),), pages=1),
    )
    with_extra = _solve(
        front,
        Section("later", (Block("stories", (own, tall), style="story"),), pages=1),
    )

    def own_rows(plan: LayoutPlan) -> int:
        return sum(1 for p in plan.placements if p.item_version_id == own.item_version_id)

    def own_partial(plan: LayoutPlan) -> bool:
        return any(
            cut.item_version_id == own.item_version_id and cut.params.get("partial") is True
            for cut in plan.cuts
        )

    assert own_rows(without) == own_rows(with_extra)
    assert own_partial(without) == own_partial(with_extra)
