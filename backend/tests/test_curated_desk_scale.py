"""A small pool under desk pressure keeps every source exactly once."""

from collections import Counter

from app.curated.editor import edit
from app.curated.editor.constants import BRIEFS_PER_DESK, RUNDOWN_ROWS
from tests.curated_editor_fixtures import edition, facts
from tests.test_curated_editor_corpus import _placed

SHARED_SOURCE = "src-shared"
POOL_SIZE = 28


def test_short_sources_are_all_placed_once_when_the_caps_drop_rows() -> None:
    """The row cap and the briefing cap cut lines, not sources."""
    # The last short article becomes the fallback feature, so the shared pair sits just before it.
    shared = range(POOL_SIZE - 4, POOL_SIZE - 2)
    pool = [
        facts(
            f"i{n:02d}",
            minutes=1,
            words=12,
            source=SHARED_SOURCE if n in shared else f"src{n:02d}",
            creator=f"Writer {n:02d}",
            outlet="Shared Desk" if n in shared else f"Outlet {n:02d}",
        )
        for n in range(POOL_SIZE)
    ]
    plan = edit(edition(*pool, source_desks={}))
    placed = _placed(plan)
    expected = [item.item_id for item in pool]

    assert Counter(placed) == Counter(expected)
    assert len(placed) == len(set(placed)) == len(pool)
    assert set(placed) == set(expected)

    features = [feature.item_id for feature in plan.features]
    paired = [item_id for pairing in plan.pairings for item_id in pairing.item_ids]
    rows = [item_id for group in plan.rundown for item_id in group.item_ids]
    more = [item_id for entry in plan.rundown_more for item_id in entry.item_ids]
    news = next(desk for desk in plan.desks if desk.desk_id == "news")

    assert len(rows) <= RUNDOWN_ROWS
    assert len(rows) + len(more) > RUNDOWN_ROWS, "the row cap had to cut something"
    assert news.format == "briefing"
    assert len(news.briefs) == BRIEFS_PER_DESK
    assert any(reason.code == "brief_cap" for reason in news.reasons)
    assert len(features) + len(paired) + len(rows) + len(more) + len(plan.coming_up) == len(pool)
    assert plan.rundown_more
    assert all(entry.count == len(entry.item_ids) for entry in plan.rundown_more)
    assert any(
        entry.source_id == SHARED_SOURCE and entry.count >= 2 for entry in plan.rundown_more
    ), "the shared source keeps one count for both leftovers"
