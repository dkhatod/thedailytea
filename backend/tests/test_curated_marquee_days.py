"""Falsifiers for the marquee days: the count must select the watch form route.

A three- or five-show morning is a marquee, and the only thing that makes the engine draw
one is `forms.json`'s rung: `select_routes` needs the items' shape to match the route's
(`programme`), their entries to be present, and the count to fall in 3..5. A projected day
whose items came from a *trending* capture prints them as `ranking` cards with no episode,
so the route never fires and the page falls back to a rundown — the defect these falsifiers
name. The days are built from the real 2026-11-28 capture with the episode projected as the
show's stated next airing minus one (`evidence/page-shapes/marquee-corpus`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.curated.dev import review
from app.curated.editor.direction import printed_items
from app.curated.editor.route import select_routes
from app.curated.styles import load_style

#: The worktree this lane runs in: the marquee corpus rides with its evidence folder.
REPO = Path(__file__).resolve().parents[2]

CORPUS = REPO / "harness-local/agent-workflow/evidence/page-shapes/marquee-corpus"
if not CORPUS.is_dir():
    pytest.skip("the marquee corpus is not in this checkout", allow_module_level=True)


@pytest.mark.parametrize(
    ("day", "shows"), [("scenario-watch-marquee-3", 3), ("scenario-watch-marquee-5", 5)]
)
def test_a_three_and_a_five_show_day_select_the_watch_route(day: str, shows: int) -> None:
    """The count picks the rung, and the rung names the marquee shape."""
    style = load_style()
    review.MEASURED = CORPUS / "measured"
    edition = review.one_day_edition(day, directory=CORPUS, desks=True)
    items, entries = printed_items(edition.plan, {i.item_id: i for i in edition.pool})
    assert len(items) == shows, f"{day} printed {len(items)} items"
    shapes = {item.shape for item in items}
    assert shapes == {"programme"}, f"{day}: the desk printed {shapes}, so no watch route matches"
    assert entries, f"{day}: no entries, so `entries present` fails and no route matches"
    decisions = select_routes(
        items,
        entries,
        style=style,
        desk_ids=style.desk_ids(),
        desks={desk.desk_id for desk in edition.plan.desks if desk.item_ids},
    )
    assert [one.selection.route_id for one in decisions] == ["anime.grid"], decisions
    rung = decisions[0].route.rungs[decisions[0].rung]
    assert (rung.min_entries, rung.max_entries) == (3, 5), (rung.min_entries, rung.max_entries)
    assert rung.composition == "watch.p1", rung.composition
    assert edition.plan.art.route is not None, "the art direction states no route"
