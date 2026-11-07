"""Conditional fixed-layout probe: a continuing tile grid and its neighboring band."""

import inspect
import uuid

import pytest

from app.composition import walk
from app.composition.facets import facets_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.page_snapshot import PageContractError
from app.composition.sheet import Paper
from app.composition.typography import TypeSpec


@pytest.mark.parametrize("narrow_and_continuation", [False, True])
def test_narrow_grid_and_neighboring_band(
    monkeypatch: pytest.MonkeyPatch, narrow_and_continuation: bool
) -> None:
    original_new_page = Paper.new_page
    calls = 0

    def guarded(paper: Paper) -> Paper | None:
        nonlocal calls
        calls += 1
        if calls > 100:
            raise RuntimeError("page guard exceeded")
        return original_new_page(paper)

    monkeypatch.setattr(Paper, "new_page", guarded)
    if narrow_and_continuation:
        # Test-only approximation of two independent proposed changes. This is
        # not a production-safe tile walker or a general band-first algorithm.
        source = inspect.getsource(walk._place_tile)
        replacements = {
            "across = 3 if span >= 9 else 2": "across = 3 if span >= 9 else 1",
            "max(1, (budget - spent) // tile_rows)": (
                "max(1 if spent == 0 else 0, (budget - spent) // tile_rows)"
            ),
            "if fits < 1 and budget is not None and spent > 0:": (
                "if fits < 1 and budget is not None and spent > 0 and spent + tile_rows > budget:"
            ),
        }
        for old, new in replacements.items():
            assert source.count(old) == 1
            source = source.replace(old, new)
        namespace: dict[str, object] = {}
        exec(source, vars(walk), namespace)  # noqa: S102 — isolated test experiment
        monkeypatch.setattr(walk, "_place_tile", namespace["_place_tile"])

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

    def compose():
        return place(
            sections=[
                Section(
                    "watch",
                    (Block("video", videos, media="video", height="page"), Block("news", stories)),
                    pages=None,
                )
            ],
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[6, 6]],
            masthead=True,
        )

    if not narrow_and_continuation:
        with pytest.raises(PageContractError, match="characters per line"):
            compose()
        return
    result = compose()
    video = [item for item in result.placements if item.block_key == "video"]
    news = [item for item in result.placements if item.block_key == "news"]
    assert [item.page for item in video] == ["A1", "A1", "A2"]
    assert len(news) == 5 and {item.page for item in news} == {"A2"}
    assert {item.col for item in news} == {6}
    assert len(result.cuts) == 27


@pytest.mark.parametrize("overflow", [False, True])
def test_manually_split_grid_illustrates_a_legal_band_arrangement(
    monkeypatch: pytest.MonkeyPatch, overflow: bool
) -> None:
    # Artificial separate blocks show geometry only. They do not preserve a
    # single grid's budget, shared aspect, cuts, identity or selection contract.
    source = inspect.getsource(walk._place_tile)
    before = "across = 3 if span >= 9 else 2"
    assert source.count(before) == 1
    source = source.replace(before, "across = 3 if span >= 9 else 1")
    namespace: dict[str, object] = {}
    exec(source, vars(walk), namespace)  # noqa: S102 — isolated test experiment
    monkeypatch.setattr(walk, "_place_tile", namespace["_place_tile"])

    original_new_page = Paper.new_page
    calls = 0

    def guarded(paper: Paper) -> Paper | None:
        nonlocal calls
        calls += 1
        if calls > 100:
            raise RuntimeError("page guard exceeded")
        return original_new_page(paper)

    monkeypatch.setattr(Paper, "new_page", guarded)
    videos = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            title=f"Video {i}",
            item_type="video",
            facets=facets_of("video", f"Video {i}", {"channel": "Channel"}),
        )
        for i in range(3)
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
    result = place(
        sections=[
            Section(
                "watch",
                (
                    Block("video_first", videos[:2], media="video"),
                    Block("news", stories),
                    Block("video_later", videos[2:], media="video"),
                ),
                pages=None,
            )
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[6, 6, 6]],
        masthead=True,
        overflow=overflow,
    )
    positions = [(item.block_key, item.page, item.col) for item in result.placements]
    assert positions.count(("video_first", "A1", 0)) == 2
    assert positions.count(("news", "A1", 6)) == 4
    assert positions.count(("news", "A2", 0)) == 1
    assert positions.count(("video_later", "A2", 6)) == 1
    assert len(positions) == 8 and not result.cuts
