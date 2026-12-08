"""Capped, unclassified versions remain countable without invented facts."""

from dataclasses import replace

from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts


def test_capped_source_remainder_has_no_invented_item_ids_or_desk() -> None:
    plan = edit(
        replace(edition(facts("a")), source_desks={}, capped_sources={"src1": ("Harbour Notes", 4)})
    )
    more = next(m for m in plan.rundown_more if m.desk_id is None)
    assert more.count == 4
    assert more.item_ids == []
    assert more.capped_count == 4
