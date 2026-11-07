"""Test-only band-first tile continuation: one fixed-span dynamic section.

The scheduler is deliberately local to this probe. It is not safe production
code and does not model multiple candidates, failures, or multiple tile grids.
"""

import inspect
import uuid

import pytest

from app.composition import walk
from app.composition.facets import facets_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.plan import solve
from app.composition.sheet import Paper
from app.composition.typography import TypeSpec


@pytest.mark.parametrize("overflow", [False, True])
@pytest.mark.parametrize("automatic", [False, True])
def test_parked_grid_resumes_with_block_identity_and_height_budget(
    monkeypatch: pytest.MonkeyPatch, overflow: bool, automatic: bool
) -> None:
    original_new_page = Paper.new_page
    calls = 0

    def guard(paper: Paper) -> Paper | None:
        nonlocal calls
        calls += 1
        if calls > 100:
            raise RuntimeError("page guard exceeded")
        return original_new_page(paper)

    monkeypatch.setattr(Paper, "new_page", guard)
    parked: list[tuple[Block, Section, int, str, int, int]] = []
    state: dict[str, object] = {"parked": parked, "resume": None, "draining": False}
    namespace = dict(vars(walk))
    namespace["_experiment_state"] = state
    source = inspect.getsource(walk._place_tile)
    substitutions = {
        "across = 3 if span >= 9 else 2": "across = 3 if span >= 9 else 1",
        "max(1, (budget - spent) // tile_rows)": (
            "max(1 if spent == 0 else 0, (budget - spent) // tile_rows)"
        ),
        "    index = 0\n    while index < len(items):": (
            "    index = 0\n"
            "    if _experiment_state['resume'] is not None:\n"
            "        index, spent = _experiment_state['resume']\n"
            "    while index < len(items):"
        ),
        "        if fits < 1 and budget is not None and spent > 0:": (
            "        if fits < 1 and budget is not None and spent > 0 "
            "and spent + tile_rows > budget:"
        ),
        "        if fits < 1:\n            opened = walk.paper.new_page()": (
            "        if fits < 1:\n"
            "            if index and not _experiment_state['draining']:\n"
            "                _experiment_state['parked'].append("
            "(block, section, span, look, index, spent))\n"
            "                return\n"
            "            opened = walk.paper.new_page()"
        ),
    }
    for old, new in substitutions.items():
        assert source.count(old) == 1
        source = source.replace(old, new)
    exec(source, namespace)  # noqa: S102 — deliberately isolated test-only experiment

    def drain(paper_walk):
        while parked:
            block, section, span, look, index, spent = parked.pop(0)
            if paper_walk.paper.page.col + span > paper_walk.geometry.columns:
                paper_walk.paper = paper_walk.paper.next_band()
            paper_walk.paper = paper_walk.paper.new_block()
            state["resume"] = (index, spent)
            state["draining"] = True
            try:
                namespace["_place_tile"](paper_walk, block, section=section, span=span, look=look)
            finally:
                state["resume"] = None
                state["draining"] = False
            paper_walk.paper = paper_walk.paper.move_col(span)

    namespace["_experiment_drain"] = drain
    section_source = inspect.getsource(walk._walk_section)
    needle = "    walk.presented(started_at, presented)"
    assert section_source.count(needle) == 1
    section_source = section_source.replace(needle, "    _experiment_drain(walk)\n" + needle)
    exec(section_source, namespace)  # noqa: S102 — deliberately isolated test-only experiment
    monkeypatch.setattr(walk, "_walk_section", namespace["_walk_section"])

    videos = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            title=f"Video {i}",
            item_type="video",
            facets=facets_of("video", f"Video {i}", {"channel": "Channel"}),
        )
        for i in range(30)
    )
    stories = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="A short news story. " * 8,
            title=f"Story {i}",
            item_type="article",
        )
        for i in range(5)
    )
    sections = [
        Section(
            "watch",
            (Block("video", videos, media="video", height="page"), Block("news", stories)),
            pages=None,
        )
    ]
    if automatic:
        result = solve(
            sections=sections, geometry=PageGeometry(), type_spec=TypeSpec(), overflow=overflow
        )
    else:
        result = place(
            sections=sections,
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[6, 6]],
            masthead=True,
            overflow=overflow,
        )
    video = [item for item in result.placements if item.block_key == "video"]
    news = [item for item in result.placements if item.block_key == "news"]
    if automatic:
        assert [item.page for item in video] == ["A1"] * 9 + ["A2"] * 3
        assert [item.page for item in news] == ["A1"] + ["A2"] * 4
        printed = 12
        tile_rows = {(item.page, item.row, item.row_span) for item in video}
        assert sum(row_span for _, _, row_span in tile_rows) == 32
        assert {item.row_span for item in video} == {8}
    else:
        assert [(item.page, item.col) for item in video] == [("A1", 0), ("A1", 0), ("A2", 6)]
        assert [(item.page, item.col) for item in news] == [("A1", 6)] * 4 + [("A2", 0)]
        printed = 3
        assert sum(item.row_span for item in video) == 33  # Next row needs 11 of 40.
    assert [item.item_version_id for item in video] == [
        item.item_version_id for item in videos[:printed]
    ]
    assert all(item.display["aspect"] == video[0].display["aspect"] for item in video)
    assert len(result.cuts) == 30 - printed
    assert {cut.item_version_id for cut in result.cuts} == {
        item.item_version_id for item in videos[printed:]
    }
    assert all(
        cut.params["block"] == "video" and cut.params["reason"] == "height" for cut in result.cuts
    )
    assert not state["parked"] and state["resume"] is None
    if automatic:
        repeated = solve(
            sections=sections, geometry=PageGeometry(), type_spec=TypeSpec(), overflow=overflow
        )
        assert repeated.placements == result.placements
        assert repeated.cuts == result.cuts
        assert not state["parked"] and state["resume"] is None
