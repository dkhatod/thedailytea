"""What the grid can and cannot print, now that a stalled page ends the grid.

The `FixedPoint` interruption these tests used to need is gone: the walk's
progress guard records the cut. The measurements below still decide which grids
are printable, and they do not choose a surviving subset (that is tile recovery).
"""

import inspect
import uuid

import pytest

from app.composition import look_measure
from app.composition.facets import Art, Facets, facets_of
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place
from app.composition.sheet import Paper
from app.composition.typography import TypeSpec


class FixedPoint(Exception):
    """Stop the known loop after observing its unchanged transition."""


def _video(channel: str) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="Video",
        item_type="video",
        # A tile is a picture: a video with no thumbnail is refused one by the
        # capability gate, and this probe is about the grid, not the material.
        facets=facets_of(
            "video", "Video", {"channel": channel, "image": {"url": "https://i.example/v.jpg"}}
        ),
    )


def _grid_fits(items: tuple[BlockItem, ...]) -> bool:
    result = place(
        sections=[Section("watch", (Block("video", items, media="video"),), pages=None)],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )
    return not result.cuts and {p.item_version_id for p in result.placements} == {
        item.item_version_id for item in items
    }


def _trace_tile_page_opens(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    original = Paper.new_page
    events: list[tuple] = []

    def traced(paper: Paper) -> Paper | None:
        opened = original(paper)
        frame = inspect.currentframe()
        assert frame is not None and frame.f_back is not None
        caller = frame.f_back
        assert caller is not None
        if caller.f_code.co_name == "open_page":
            # The walk opens pages through one guard now, so the placer is one
            # frame further back.
            caller = caller.f_back
            assert caller is not None
        if caller.f_code.co_name == "place_tile":
            events.append(
                (
                    paper.page.ref,
                    opened.page.ref if opened else None,
                    opened == paper,
                    caller.f_locals["index"],
                    caller.f_locals["fits"],
                    caller.f_locals["tile_rows"],
                )
            )
        return opened

    monkeypatch.setattr(Paper, "new_page", traced)
    return events


def test_current_page_shortage_is_not_fresh_page_no_fit(monkeypatch: pytest.MonkeyPatch) -> None:
    events = _trace_tile_page_opens(monkeypatch)
    # The story fills the page and leaves less than one tile row on it: that is
    # the shortage this probe distinguishes from "no page could hold it".
    story = BlockItem(
        item_version_id=uuid.uuid4(), text="text " * 400, title="Story", item_type="article"
    )
    video = _video("text " * 105)
    section = Section(
        "watch", (Block("story", (story,)), Block("video", (video,), media="video")), pages=None
    )
    result = place(
        sections=[section],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12, 12]],
        masthead=True,
    )
    assert len(events) == 1
    assert events[0][:5] == ("A1", "A2", False, 0, 0)
    assert [(p.page, p.item_version_id) for p in result.placements if p.role == "tile"] == [
        ("A2", video.item_version_id)
    ]


@pytest.mark.parametrize("oversized_first", [False, True])
def test_stalled_shared_grid_does_not_prove_every_item_is_unplaceable(
    monkeypatch: pytest.MonkeyPatch, oversized_first: bool
) -> None:
    _trace_tile_page_opens(monkeypatch)
    healthy = _video("Channel")
    oversized = _video("description " * 2000)
    control = place(
        sections=[Section("watch", (Block("video", (healthy,), media="video"),), pages=None)],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )
    assert any(p.item_version_id == healthy.item_version_id for p in control.placements)
    items = (oversized, healthy) if oversized_first else (healthy, oversized)
    plan = place(
        sections=[Section("watch", (Block("video", items, media="video"),), pages=None)],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )
    # The grid keeps the largest set that fits, so the healthy tile prints and
    # only the oversized one is cut.
    assert [p.item_version_id for p in plan.placements] == [healthy.item_version_id]
    assert [cut.item_version_id for cut in plan.cuts] == [oversized.item_version_id]
    assert {cut.code for cut in plan.cuts} == {"cut_unplaceable"}
    assert _grid_fits((healthy,))
    assert not _grid_fits((oversized,))


def test_two_oversized_captions_defeat_single_removal(monkeypatch: pytest.MonkeyPatch) -> None:
    _trace_tile_page_opens(monkeypatch)
    first, second = _video("description " * 2000), _video("description " * 2000)
    healthy = _video("Channel")
    items = (first, second, healthy)
    assert not _grid_fits(items)
    assert all(not _grid_fits(items[:i] + items[i + 1 :]) for i in range(len(items)))
    assert _grid_fits((healthy,))


def test_aspect_caption_interaction_has_two_sufficient_removals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _trace_tile_page_opens(monkeypatch)

    def video(aspect: tuple[int, int], caption_words: int) -> BlockItem:
        return BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            title="Video",
            item_type="video",
            facets=Facets(
                title="Video",
                subtitle="text " * caption_words,
                art=Art("https://example.com/a", aspect),
            ),
        )

    tall = video((1, 3), 0)
    long_caption = video((16, 9), 205)
    assert _grid_fits((tall,))
    assert _grid_fits((long_caption,))
    assert not _grid_fits((tall, long_caption))
    # The block picks the first art's aspect when the counts tie.
    assert _grid_fits((long_caption, tall))
    # Test-only presentation override: keep authored order, use the wider crop.
    monkeypatch.setattr(look_measure, "tile_aspects", lambda arts, fallback: (16, 9))
    adapted = place(
        sections=[
            Section("watch", (Block("video", (tall, long_caption), media="video"),), pages=None)
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )
    assert [p.item_version_id for p in adapted.placements] == [
        tall.item_version_id,
        long_caption.item_version_id,
    ]
    assert all(p.display["aspect"] == [16, 9] for p in adapted.placements)
    assert not adapted.cuts


def test_individual_no_fit_can_fit_in_a_wider_shared_aspect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _trace_tile_page_opens(monkeypatch)

    def video(aspect: tuple[int, int]) -> BlockItem:
        return BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            title="Video",
            item_type="video",
            facets=Facets(title="Video", art=Art("https://example.com/a", aspect)),
        )

    tall = video((1, 20))
    wide1 = video((16, 9))
    wide2 = video((16, 9))
    assert not _grid_fits((tall,))
    assert _grid_fits((tall, wide1, wide2))
