"""One narrow contract: a source's printed display name comes from its facts."""

from __future__ import annotations

from app.curated.contracts.facts import Creator, source_display_name
from tests.curated_editor_fixtures import facts


def test_stated_publisher_name_wins_over_the_creator() -> None:
    item = facts("i1").model_copy(
        update={"source_name": "The Verge", "source_name_kind": "stated", "outlet": "theverge"}
    )
    assert source_display_name(item) == "The Verge"


def test_plugin_label_is_a_publisher_name() -> None:
    item = facts("i1").model_copy(update={"source_name": "AniList", "source_name_kind": "label"})
    assert source_display_name(item) == "AniList"


def test_a_domain_uses_the_display_name_in_facts_not_the_domain() -> None:
    creator = Creator(creator_id="src:front", name="Hacker News: Front Page")
    item = (
        facts("i1")
        .model_copy(
            update={"source_name": "hnrss", "source_name_kind": "domain", "outlet": "hnrss"}
        )
        .model_copy(update={"creator": creator})
    )
    assert source_display_name(item) == "Hacker News: Front Page"


def test_omitted_name_falls_back_to_the_creator_display_name() -> None:
    item = facts("i1").model_copy(update={"source_name": None, "source_name_kind": "omitted"})
    assert source_display_name(item) == item.creator.name


def test_no_display_name_at_all_prints_nothing() -> None:
    item = facts("i1").model_copy(update={"source_name": None, "source_name_kind": "omitted"})
    item = item.model_copy(update={"creator": item.creator.model_copy(update={"name": ""})})
    assert source_display_name(item) is None
