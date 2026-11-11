"""The tile grid now ends instead of repeating a page (ADR-0052).

These tests used to have to interrupt a loop. The walk's progress guard finds the
unchanged page, records why the grid cannot print, and returns.
"""

import uuid

import pytest

from app.composition.facets import Art, Facets, facets_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.plan import solve
from app.composition.sheet import Paper
from app.composition.typography import TypeSpec


@pytest.mark.parametrize("automatic", [False, True])
@pytest.mark.parametrize("oversized_first", [False, True])
def test_an_oversized_tile_ends_the_grid_instead_of_repeating_a_page(
    monkeypatch: pytest.MonkeyPatch, automatic: bool, oversized_first: bool
) -> None:
    class RepeatedPage(Exception):
        pass

    original = Paper.new_page
    unchanged = 0

    def guard(paper: Paper) -> Paper | None:
        nonlocal unchanged
        opened = original(paper)
        if opened == paper:
            unchanged += 1
            if unchanged == 3:
                raise RepeatedPage
        return opened

    monkeypatch.setattr(Paper, "new_page", guard)
    tile = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="Video",
        item_type="video",
        facets=facets_of("video", "Video", {"channel": "description " * 2000}),
    )
    healthy = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="Short video",
        item_type="video",
        facets=facets_of("video", "Short video", {"channel": "Channel"}),
    )
    control = solve(
        sections=[Section("watch", (Block("video", (healthy,), media="video"),))],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
    )
    assert any(p.item_version_id == healthy.item_version_id for p in control.placements)
    items = (tile, healthy) if oversized_first else (healthy, tile)
    section = Section("watch", (Block("video", items, media="video"),))
    if automatic:
        plan = solve(sections=[section], geometry=PageGeometry(), type_spec=TypeSpec())
    else:
        plan = place(
            sections=[section],
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[12]],
            masthead=False,
        )
    # No repeat happened, and the grid says why it could not print.
    assert unchanged == 0
    assert plan.cuts


@pytest.mark.parametrize("tall_aspect, stalls", [((1, 4), True), ((1, 3), False)])
def test_first_page_subset_can_strand_or_preserve_continuation(
    monkeypatch: pytest.MonkeyPatch, tall_aspect: tuple[int, int], stalls: bool
) -> None:
    original = Paper.new_page
    repeats = 0

    def guard(paper: Paper) -> Paper | None:
        nonlocal repeats
        opened = original(paper)
        if opened == paper:
            repeats += 1
        return opened

    monkeypatch.setattr(Paper, "new_page", guard)

    def tile(index: int, aspect: tuple[int, int]) -> BlockItem:
        title = f"video-{index}"
        return BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            title=title,
            item_type="video",
            facets=Facets(title=title, art=Art(f"https://example.com/{index}", aspect)),
        )

    items = tuple(tile(i, tall_aspect if i < 4 else (16, 9)) for i in range(7))
    baseline = place(
        sections=[Section("watch", (Block("tiles", items, media="video"),), pages=1)],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
        overflow=True,
    )
    assert len(baseline.placements) == 7 and not baseline.cuts
    assert sum(p.page == "A1" for p in baseline.placements) == 3

    first = tuple(items[i] for i in (0, 1, 4, 5, 6))
    later = (items[2], items[3])

    def partitioned():
        return place(
            sections=[
                Section("watch", (Block("tiles", first, media="video"),), pages=None),
                Section("continuation", (Block("tiles", later, media="video"),), pages=None),
            ],
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[12], [12]],
            masthead=False,
        )

    if stalls:
        stalled = partitioned()
        assert repeats, "this is the input that used to repeat a page"
        assert stalled.cuts, "the grid must say why it cannot print"
    else:
        plan = partitioned()
        assert len(plan.placements) == 7 and not plan.cuts
        assert sum(p.page == "A1" for p in plan.placements) == 5
