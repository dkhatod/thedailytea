"""A newly supported event remains reachable before the agenda exists."""

from app.curated.editor.modes import may_print
from app.curated.editor.order import rundown
from app.curated.facts import StoredVersion, build_facts


def test_event_is_in_rundown() -> None:
    event = build_facts(
        StoredVersion(
            item_id="i",
            version_id="v",
            source_id="s",
            plugin_id="all_events",
            type="event",
            title="Show",
            outlet="Events",
            payload={},
        )
    )
    assert not may_print(event)
    groups = rundown([event], [], [], [])
    assert [item for group in groups for item in group.item_ids] == ["i"]
