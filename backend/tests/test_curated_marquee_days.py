"""The marquee's rung: a 3- and a 5-show morning must select the watch form route.

A marquee is data end to end — the count picks `forms.json`'s rung `3..5`, whose composition
is the page shape `watch.p1`. This falsifier builds the two days from the style alone (no
corpus), so CI and every worktree guard the rung contract: the route fires, its rung is the
marquee band, and the composition it names is the shape. The projected marquee days
themselves are built by `scripts/edition_reel/scenarios.py` from the tracked capture path;
their projection is guarded by `scripts/edition_reel/tests/test_marquee_days.py`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.curated.contracts.facts import Entry
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.editor.route import select_routes
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts
from tests.curated_picture_fixtures import stated_picture

STYLE = load_style()


def _entries(count: int) -> tuple[Entry, ...]:
    """`count` shows, one aired episode each: the marquee's material."""
    return tuple(
        Entry(
            entry_id=f"anilist:{210000 + index}:01",
            series=f"Show {index}",
            series_id=f"anilist:{210000 + index}",
            episode=1,
            airs_at=datetime(2026, 11, 20, 9, 0, tzinfo=UTC) + timedelta(days=index),
            picture=stated_picture(
                url=f"asset://anilist/{210000 + index}-cover.jpg",
                capacity=PictureCapacity(px_w=460, px_h=652),
            ),
            banner=stated_picture(
                url=f"asset://anilist/{210000 + index}-banner.jpg",
                capacity=PictureCapacity(px_w=1900, px_h=400),
            ),
            colour="#c1a97b",
        )
        for index in range(count)
    )


@pytest.mark.parametrize("shows", [3, 5])
def test_a_marquee_day_selects_the_watch_route_and_its_marquee_rung(shows: int) -> None:
    """Three and five shows land on the same rung, and the rung names the page shape."""
    items = [
        facts(
            f"show{index}", kind="video", title="Watching · Anime", minutes=10, picture=False
        ).model_copy(update={"shape": "programme", "entries": (entry,)})
        for index, entry in enumerate(_entries(shows))
    ]
    entries = tuple(one for item in items for one in item.entries)
    decisions = select_routes(
        items, entries, style=STYLE, desk_ids=STYLE.desk_ids(), desks={"anime"}
    )
    assert [one.selection.route_id for one in decisions] == ["anime.grid"], decisions
    decision = decisions[0]
    rung = decision.route.rungs[decision.rung]
    assert (rung.min_entries, rung.max_entries) == (3, 5), (rung.min_entries, rung.max_entries)
    assert rung.composition == "watch.p1", rung.composition
    assert STYLE.blocks[rung.composition].primitives[0].type == "regions", (
        "the marquee rung must name a page shape, not a drawer block"
    )


def test_the_wall_page_carries_no_masthead_and_a_whole_plate() -> None:
    """The masthead is the cover's alone, and a koma panel never crops through a cover.

    The wall page printed "The Daily Tea" over its art (RULING-L2.7 catch 2), and its cells
    cropped the covers through their baked titles ("RK MACH", catch 4). Both are style
    data: the wall's rows, not a drawer.
    """
    root = STYLE.blocks["watch.wall"].primitives[0]
    assert root.type == "regions"
    ids = [one.id for one in root.children]
    assert "head" not in ids, ids
    wall = next(one for one in root.children if one.id == "wall")
    repeat = wall.children[0]
    assert repeat.cell_height is None, "a wall row is as tall as its own panel, not a share"
    cell = repeat.children[0]
    picture = next(one for one in cell.children if one.type == "picture")
    assert picture.picture_fit == "width", picture.picture_fit
    assert picture.picture_anchor == "top", picture.picture_anchor
    assert picture.picture_treatment == "none", picture.picture_treatment
    # Each part names its franchise, so the desk's list never prints a show twice.
    groups = [one.group for one in cell.children if one.type == "text"]
    assert groups and all(one and one.startswith("franchise:") for one in groups), groups
