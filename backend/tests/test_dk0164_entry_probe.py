"""Characterize an existing opening-space reason mismatch."""

import uuid

from app.composition.layout import Block, BlockItem, PageGeometry, Section, place, solve
from app.composition.typography import TypeSpec


def test_opening_only_entry_is_reported_as_an_opening_shortage() -> None:
    """It fits a later page, so it is not unplaceable: the page could not open.

    This test used to record `cut_unplaceable` for an entry that prints fine at
    the same width on B2. The progress guard names the real cause (ADR-0052).
    """
    front = BlockItem(item_version_id=uuid.uuid4(), text="Short.", title="Front")
    short = BlockItem(item_version_id=uuid.uuid4(), text="", title="Short", item_type="podcast")
    large = BlockItem(
        item_version_id=uuid.uuid4(), text="", title="wide " * 270, item_type="podcast"
    )

    def layout(items: tuple[BlockItem, ...]):
        return place(
            sections=[
                Section("front", (Block("lead", (front,)),), pages=None),
                Section("listen", (Block("rows", items, look="row"),), pages=None),
            ],
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[12], [4]],
            masthead=False,
        )

    opening = layout((large,))
    later = layout((short, large))
    assert opening.cuts[0].code == "cut_moved_for_space"
    assert opening.cuts[0].params["reason"] == "opening"
    assert [
        (p.page, p.display["look"])
        for p in later.placements
        if p.item_version_id == large.item_version_id
    ] == [("B2", "row")]


def test_automatic_solver_skips_a_single_brief_block_without_a_cut() -> None:
    item = BlockItem(item_version_id=uuid.uuid4(), text="Short.", title="Short")
    sections = [Section("briefs", (Block("brief", (item,), style="brief"),), pages=None)]
    kwargs = {"sections": sections, "geometry": PageGeometry(), "type_spec": TypeSpec()}
    fixed = place(**kwargs, spans=[[4]], masthead=False)
    automatic = solve(**kwargs, masthead=False)
    assert [p.item_version_id for p in fixed.placements] == [item.item_version_id]
    assert automatic.placements == ()
    assert automatic.cuts == ()


def test_story_height_is_ignored_by_current_layout() -> None:
    items = tuple(
        BlockItem(item_version_id=uuid.uuid4(), text="harbour " * 30, title=f"Story {i}")
        for i in range(4)
    )

    def layout(selected: tuple[BlockItem, ...], height: str | None):
        return place(
            sections=[Section("news", (Block("main", selected, height=height),), pages=None)],
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[12]],
            masthead=False,
        )

    unbounded = layout(items, None)
    quarter = layout(items, "quarter")
    assert len(unbounded.placements) == len(quarter.placements) == 4
    assert not unbounded.cuts and not quarter.cuts
    # A prospective whole-item policy would admit the first but not the second
    # in this isolated example; that policy is not implemented.
    assert sum(p.row_span for p in layout(items[:1], None).placements) == 8
    assert sum(p.row_span for p in layout(items[:2], None).placements) == 15
