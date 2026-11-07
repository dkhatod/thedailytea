"""Characterize an unsafe test-only scheduler with two grids and a story.

This is not a production implementation. An automatic candidate is rejected
because the resumed grid overlaps a story continuation. A second test-only
variant advances past the tail's band; it is not an approved page policy.
"""

import inspect
import uuid

import pytest

from app.composition import walk
from app.composition.facets import facets_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.page_snapshot import PageContractError
from app.composition.plan import solve
from app.composition.sheet import Paper
from app.composition.typography import TypeSpec


@pytest.mark.parametrize("overflow", [False, True])
@pytest.mark.parametrize(
    ("automatic", "advance_tail_band", "inject_failure", "cleanup_on_exit"),
    [
        (False, False, False, False),
        (True, False, False, False),
        (False, True, False, False),
        (True, True, False, False),
        (False, False, True, False),
        (False, False, True, True),
    ],
)
def test_two_grids_and_neighboring_stories(
    monkeypatch: pytest.MonkeyPatch,
    overflow: bool,
    automatic: bool,
    advance_tail_band: bool,
    inject_failure: bool,
    cleanup_on_exit: bool,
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
    state: dict[str, object] = {
        "parked": parked,
        "resume": None,
        "draining": False,
        "fail": inject_failure,
    }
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
        if advance_tail_band and state.get("tail_drained") and parked:
            paper_walk.paper = paper_walk.paper.next_band()
        state["tail_drained"] = False
        while parked:
            block, section, span, look, index, spent = parked.pop(0)
            if paper_walk.paper.page.col + span > paper_walk.geometry.columns:
                paper_walk.paper = paper_walk.paper.next_band()
            paper_walk.paper = paper_walk.paper.new_block()
            state["resume"] = (index, spent)
            state["draining"] = True
            try:
                if state["fail"]:
                    raise RuntimeError("injected resume failure")
                namespace["_place_tile"](paper_walk, block, section=section, span=span, look=look)
            finally:
                state["resume"] = None
                state["draining"] = False
            paper_walk.paper = paper_walk.paper.move_col(span)

    story_tails = []

    def record_story_tails(paper_walk, parts, *, section):
        start = len(paper_walk.placed)
        walk._drain_parts(paper_walk, parts, section=section)
        story_tails.extend(paper_walk.placed[start:])
        state["tail_drained"] = True

    namespace["_drain_parts"] = record_story_tails
    namespace["_experiment_drain"] = drain
    section_source = inspect.getsource(walk._walk_section)
    needle = "    walk.presented(started_at, presented)"
    assert section_source.count(needle) == 1
    section_source = section_source.replace(needle, "    _experiment_drain(walk)\n" + needle)
    exec(section_source, namespace)  # noqa: S102 — deliberately isolated test-only experiment

    def guarded_section(*args, **kwargs):
        try:
            return namespace["_walk_section"](*args, **kwargs)
        finally:
            if cleanup_on_exit:
                parked.clear()

    monkeypatch.setattr(walk, "_walk_section", guarded_section)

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
            text="A longer news story with enough detail to continue across pages. " * 60,
            blocks=tuple(
                {
                    "kind": "paragraph",
                    "text": "harbour council budget transit report residents " * 12,
                }
                for _ in range(12)
            ),
            title=f"Story {i}",
            item_type="article",
        )
        for i in range(1)
    )
    videos2 = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            title=f"Second video {i}",
            item_type="video",
            facets=facets_of("video", f"Second video {i}", {"channel": "Channel"}),
        )
        for i in range(30)
    )
    sections = [
        Section(
            "watch",
            (
                Block("video", videos, media="video", height="page"),
                Block("video2", videos2, media="video", height="page"),
                Block("news", stories, look="story"),
            ),
            pages=None,
        )
    ]
    if inject_failure:
        # A failed candidate leaves another grid in the shared external queue.
        with pytest.raises(RuntimeError, match="injected resume failure"):
            place(
                sections=sections,
                geometry=PageGeometry(),
                type_spec=TypeSpec(),
                spans=[[4, 4, 4]],
                masthead=True,
                overflow=overflow,
            )
        assert len(parked) == (0 if cleanup_on_exit else 1)
        assert state["resume"] is None and state["draining"] is False
        state["fail"] = False
        if cleanup_on_exit:
            retried = place(
                sections=sections,
                geometry=PageGeometry(),
                type_spec=TypeSpec(),
                spans=[[4, 4, 4]],
                masthead=True,
                overflow=overflow,
            )
            clean = place(
                sections=sections,
                geometry=PageGeometry(),
                type_spec=TypeSpec(),
                spans=[[4, 4, 4]],
                masthead=True,
                overflow=overflow,
            )
            assert retried.placements == clean.placements
            assert retried.cuts == clean.cuts
        else:
            # Retrying without clearing that queue mixes placements across attempts.
            with pytest.raises(PageContractError, match="continuation_width"):
                place(
                    sections=sections,
                    geometry=PageGeometry(),
                    type_spec=TypeSpec(),
                    spans=[[4, 4, 4]],
                    masthead=True,
                    overflow=overflow,
                )
        return
    if automatic:
        if not advance_tail_band:
            # This documents a prototype defect, not a desired production result.
            with pytest.raises(PageContractError, match=r"news overlaps video"):
                solve(
                    sections=sections,
                    geometry=PageGeometry(),
                    type_spec=TypeSpec(),
                    overflow=overflow,
                )
        else:
            result = solve(
                sections=sections, geometry=PageGeometry(), type_spec=TypeSpec(), overflow=overflow
            )
            repeated = solve(
                sections=sections, geometry=PageGeometry(), type_spec=TypeSpec(), overflow=overflow
            )
            assert result.placements == repeated.placements
            assert result.cuts == repeated.cuts
            assert {p.page for p in result.placements if p.block_key == "news"} == {
                "A3",
                "A4",
                "A5",
            }
            assert {p.page for p in result.placements if p.block_key == "video"} == {"A1", "A6"}
        assert any(part.block_key == "news" and part.block_start > 0 for part in story_tails)
        return
    else:
        result = place(
            sections=sections,
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[4, 4, 4]],
            masthead=True,
            overflow=overflow,
        )
    # At this narrow fixed span the story is rendered as a brief, not a tail.
    for key, items, col in (("video", videos, 0), ("video2", videos2, 4)):
        placed = [item for item in result.placements if item.block_key == key]
        assert [(item.page, item.col) for item in placed] == [("A1", col)] * 3 + [("A2", col)]
        assert [item.item_version_id for item in placed] == [
            item.item_version_id for item in items[:4]
        ]
        assert {cut.item_version_id for cut in result.cuts if cut.params.get("block") == key} == {
            item.item_version_id for item in items[4:]
        }
    assert not state["parked"] and state["resume"] is None
