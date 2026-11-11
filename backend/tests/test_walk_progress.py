"""The walk always makes progress: no page opens twice into the same state.

ADR-0052 progress obligation. A page that comes back unchanged cannot help the
unit that asked for it, so the walk records a truthful cut and moves on. Before
this guard, four service-reachable inputs looped until the process was killed.
"""

from __future__ import annotations

import uuid

from app.composition.arrange import Block, BlockItem
from app.composition.facets import Art, Facets, facets_of
from app.composition.layout import PageGeometry, Section, place, solve
from app.composition.plan import LayoutPlan
from app.composition.typography import TypeSpec
from app.composition.walk import REASON_OPENING
from tests.test_layout_pages import _story as _paragraphs


def _story(title: str, text: str = "") -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text=text,
        title=title,
        item_type="story",
        facets=facets_of("story", title, {}),
    )


def _video(title: str, subtitle: str = "", art: Art | None = None) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title=title,
        item_type="video",
        facets=Facets(title=title, subtitle=subtitle or None, art=art),
    )


def _reason_of(plan: LayoutPlan) -> str | None:
    reason = plan.cuts[0].params.get("reason") if plan.cuts else None
    return reason if isinstance(reason, str) else None


def test_an_entry_that_cannot_open_a_page_is_cut_with_the_opening_reason() -> None:
    """The row fits a *later* page but not the page it opens, so it is not unplaceable."""
    front = _story("Front", "Short.")
    wide = BlockItem(item_version_id=uuid.uuid4(), text="", title="wide " * 270)
    plan = place(
        sections=[
            Section("front", (Block("lead", (front,)),), pages=None),
            Section("listen", (Block("rows", (wide,), look="row"),), pages=None),
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12], [4]],
        masthead=False,
    )

    assert [placement.item_version_id for placement in plan.placements] == [front.item_version_id]
    assert plan.cuts[0].code == "cut_moved_for_space"
    assert _reason_of(plan) == REASON_OPENING


def test_an_entry_taller_than_a_page_is_unplaceable_not_an_opening_cut() -> None:
    """The size is the problem here, so the reason says so."""
    front = _story("Front", "Short.")
    huge = BlockItem(item_version_id=uuid.uuid4(), text="", title="Very long title " * 4000)
    plan = place(
        sections=[
            Section("front", (Block("lead", (front,)),), pages=None),
            Section("listen", (Block("rows", (huge,), look="row"),), pages=None),
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12], [4]],
        masthead=False,
    )

    assert [placement.item_version_id for placement in plan.placements] == [front.item_version_id]
    assert plan.cuts[0].code == "cut_unplaceable"


def test_an_oversized_tile_grid_keeps_the_largest_printable_set() -> None:
    """One caption cannot fit a page, so the grid prints what can (ADR-0052)."""
    healthy = _video("Channel")
    oversized = _video("Video", subtitle="description " * 2000)
    plan = place(
        sections=[
            Section("watch", (Block("video", (oversized, healthy), media="video"),), pages=None)
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )

    # Terminates, keeps the tile that fits, and blames only the one that cannot.
    assert [placement.item_version_id for placement in plan.placements] == [healthy.item_version_id]
    assert [cut.item_version_id for cut in plan.cuts] == [oversized.item_version_id]
    assert plan.cuts[0].code == "cut_unplaceable"


def test_a_long_story_still_prints_across_pages() -> None:
    """The guard must not cut what a normal continuation can print."""
    plan = solve(
        sections=[
            Section("front", (Block("lead", (_story("Front", "Short."),), style="lead"),)),
            Section("news", (Block("main", (_paragraphs(120, 120, 120, 120),)),)),
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        masthead=True,
    )

    assert len({placement.page for placement in plan.placements}) > 1
    assert plan.cuts == ()


def test_a_section_that_prints_nothing_gives_its_page_back() -> None:
    """No page that opens nothing: the next section takes the letter."""
    plan = solve(
        sections=[
            Section("first", (Block("first", (_story("Gone", "harbour " * 10_000),)),)),
            Section("second", (Block("second", (_story("Here"),)),)),
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
    )

    assert [(placement.section_key, placement.page) for placement in plan.placements] == [
        ("second", "A1")
    ]
    assert plan.page_count == 1
    assert _reason_of(plan) == "front_page"


def test_a_section_that_prints_something_keeps_its_page() -> None:
    plan = solve(
        sections=[
            Section("first", (Block("first", (_story("Kept"),)),)),
            Section("second", (Block("second", (_story("Also"),)),)),
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
    )

    assert [(placement.section_key, placement.page) for placement in plan.placements] == [
        ("first", "A1"),
        ("second", "B1"),
    ]
