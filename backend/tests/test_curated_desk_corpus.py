"""Desk partition properties on each checked-in editorial fixture day."""

from collections import Counter
from dataclasses import replace

import pytest

from app.curated.editor import PRESETS, Edition
from app.curated.editor.constants import SITTING_MINUTES
from app.curated.editor.modes import read_cost
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor_corpus import _placed, corpus_days, every_day


@pytest.mark.parametrize("name,day,pool,preset", every_day())
def test_every_day_is_partitioned_and_fits(name, day, pool, preset) -> None:
    edition = Edition(
        edition_id=name,
        date=day,
        pool=pool,
        preset=preset,
        reader_name="Reader",
        facts_version="test",
        source_desks={},
    )
    plan = edit(edition)
    assert Counter(_placed(plan)) == Counter(item.item_id for item in pool)
    # The seats are the style's own sections, in print order (ADR-0134's departments are data).
    # Watching and YouTube stand side by side because the reader reads two channels (B1a, 1 Dec),
    # and Long reads is opt-in (ruling D131), so a day that states no room for it seats nothing
    # there. A section the style adds moves this list: that is the oracle doing its work.
    assert [desk.desk_id for desk in plan.desks] == [
        "news",
        "world",
        "nation",
        "business",
        "technology",
        "science",
        "health",
        "sports",
        "entertainment",
        "substack",
        "anime",
        "local",
        "watching",
        "youtube",
        "listening",
        "more",
        "practical",
    ]
    assert sum(d.given_minutes for d in plan.desks) <= SITTING_MINUTES[preset.time]
    lead = next((feature for feature in plan.features if feature.item_id == plan.lead), None)
    facts_by_id = {item.item_id: item for item in pool}
    lead_cost = read_cost(facts_by_id[lead.item_id], lead.mode) if lead else 0
    cap = SITTING_MINUTES[preset.time] * 3 // 5
    # §14.4 step 4 caps a desk that SHARES the sitting's minutes. A paper with one reading
    # desk (Long reads is opt-in, ruling D131) has nothing to share with, so that desk holds
    # the sitting; its page cap and its brief count are what bound it.
    reading = [d for d in plan.desks if d.format in {"briefing", "feature"}]
    if len(reading) > 1:
        assert all(d.given_minutes <= max(cap, lead_cost if d.lead else 0) for d in plan.desks)
    assert set(plan.desk_reasons) == {item.item_id for item in pool}
    legacy = replace(edition, source_desks=None)
    assert edit(legacy) == edit(
        Edition(
            edition_id=name,
            date=day,
            pool=pool,
            preset=preset,
            reader_name="Reader",
            facts_version="test",
        )
    )


def test_every_available_real_corpus_day() -> None:
    days = corpus_days()
    if not days:
        pytest.skip("private real corpus is unavailable")
    for name, day, pool in days:
        test_every_day_is_partitioned_and_fits(name, day, pool, PRESETS["Weekend"])
