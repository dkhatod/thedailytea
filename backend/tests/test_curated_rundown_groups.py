"""One contract-owned kind→group relation, used by flow and the editor."""

from __future__ import annotations


def test_a_returned_item_takes_its_group_from_the_contract_relation() -> None:
    from app.curated.contracts.rundown_groups import RUNDOWN_GROUPS, group_of_kind
    from app.curated.flow.returned_pairings import with_returned
    from tests.curated_editor_fixtures import facts as item_facts
    from tests.curated_fixture import load_editions, load_facts

    plan = load_editions()[0].model_copy(update={"rundown": []})
    facts = {**load_facts(), "event-1": item_facts("event-1", kind="event")}
    by_kind = {}
    for item in facts.values():
        by_kind.setdefault(item.kind, item.item_id)
    assert set(by_kind) == {
        "article",
        "episode",
        "video",
        "album",
        "track",
        "podcast",
        "upcoming",
        "event",
    }
    groups = with_returned(plan, facts, list(by_kind.values()))
    placed = {item_id: group.group_id for group in groups for item_id in group.item_ids}
    assert {kind: placed[item_id] for kind, item_id in by_kind.items()} == {
        kind: group_of_kind(kind) for kind in by_kind
    }
    assert dict(RUNDOWN_GROUPS) == {
        "read": ("article", "event"),
        "watch": ("video", "episode"),
        "listen": ("album", "track", "podcast"),
    }
