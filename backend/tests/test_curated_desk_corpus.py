"""Desk partition properties on each checked-in editorial fixture day."""

from collections import Counter
from dataclasses import replace

import pytest

from app.curated.editor import PRESETS, Edition, edit
from app.curated.editor.constants import SITTING_MINUTES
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
    assert [desk.desk_id for desk in plan.desks] == [
        "news",
        "local",
        "watching",
        "long_reads",
        "more",
    ]
    assert sum(d.given_minutes for d in plan.desks) <= SITTING_MINUTES[preset.time]
    assert all(d.given_minutes <= SITTING_MINUTES[preset.time] * 3 // 5 for d in plan.desks)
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
