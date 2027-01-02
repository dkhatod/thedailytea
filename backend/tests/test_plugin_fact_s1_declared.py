"""S1a declared facts: behaviours from manifest data and generic offer_from_declared."""

from __future__ import annotations

import copy
import importlib.util
from datetime import UTC, datetime
from typing import Any, cast

import pytest

from app.curated.facts import FactsError, StoredVersion, adapters, build_facts
from app.curated.facts.material_offers import offer_from_declared
from tests.curated_picture_fixtures import drawn_picture

PICTURE_URL = "https://example.invalid/owned/harbour-poster.png"
ALL = ("ordered_rows", "start_times", "picture", "prose")


def facts_payload(**extra: object) -> dict[str, object]:
    facts: dict[str, object] = {
        "zone": "Europe/London",
        "prose": {
            "title": "Harbour Festival 2027",
            "meta": ["Harbourlight", "12-14 June"],
            "deck": "Three days on the quay.",
            "byline": "Harbour Festival",
            "body": ["First paragraph.", "Second paragraph."],
            "reading_minutes": 3,
            "credits": ["Harbour Festival programme"],
        },
        "ordered_rows": [
            {"title": "Opening concert", "duration_s": 5400},
            {"title": "Late set"},
        ],
        "start_times": [
            {
                "id": "s1",
                "label": "Opening concert",
                "at": "2027-06-12T18:00:00+01:00",
                "end": "2027-06-12T19:30:00+01:00",
                "venue": "Quay Stage",
                "body": "Doors 17:30.",
                "credits": ["Harbour Festival"],
            }
        ],
        "picture": {
            "url": PICTURE_URL,
            "kind": "illustration",
            "credit": "Owned synthetic poster fixture",
            "caption": "Owned synthetic poster fixture, not a real event poster",
            "alt": "Abstract harbour poster",
        },
    }
    facts.update(extra)
    return {"title": "Harbour Festival 2027", "facts": facts}


def stored(**overrides: object) -> StoredVersion:
    data: dict[str, object] = {
        "item_id": "item-1",
        "version_id": "version-1",
        "source_id": "source-1",
        "plugin_id": "festival_schedule_demo",
        "type": "festival@1",
        "payload": facts_payload(),
        "title": "Harbour Festival 2027",
        "url": "https://example.invalid/festival",
        "published_at": datetime(2027, 6, 1, 9, 0, tzinfo=UTC),
        "outlet": "Harbour Festival",
        "facts_contract": "facts@1",
        "facts_capabilities": ALL,
    }
    data.update(overrides)
    return StoredVersion(**cast(Any, data))


def test_the_boolean_capabilities_seam_is_gone() -> None:
    assert importlib.util.find_spec("app.curated.facts.adapters.capabilities") is None
    assert not hasattr(adapters, "CAPABILITIES")
    assert not hasattr(adapters, "Capabilities")


def test_behaviours_are_declared_on_the_stored_version() -> None:
    payload = {"title": "Six ferries, one pier", "video": {"channel_title": "Pier Weekly"}}
    declared = stored(
        plugin_id="youtube",
        type="video@1",
        payload=payload,
        facts_contract=None,
        facts_capabilities=(),
        behaviours=frozenset({"own_channel", "group_rows"}),
    )
    facts = build_facts(declared)
    assert facts.source_name == "Pier Weekly"
    assert facts.source_name_kind == "stated"
    assert facts.group_rows is True
    plain = build_facts(
        stored(
            plugin_id="youtube",
            type="video@1",
            payload=payload,
            facts_contract=None,
            facts_capabilities=(),
            behaviours=frozenset(),
        )
    )
    assert plain.source_name != "Pier Weekly"
    assert plain.group_rows is False


def test_declared_facts_build_without_an_adapters_entry() -> None:
    version = stored()
    assert version.plugin_id not in adapters.ADAPTERS
    facts = build_facts(version)
    assert facts.title == "Harbour Festival 2027"
    assert [row.title for row in facts.rows] == ["Opening concert", "Late set"]
    assert [block.text for block in facts.body] == ["First paragraph.", "Second paragraph."]
    assert facts.source_plugin == "festival_schedule_demo"


def test_invalid_declared_payload_is_a_facts_refusal_without_content() -> None:
    doc = facts_payload()
    facts_block = doc["facts"]
    assert isinstance(facts_block, dict)
    facts_block["prose"]["deck"] = "SECRET-ITEM-CONTENT"
    facts_block["ordered_rows"] = []
    with pytest.raises(FactsError) as error:
        build_facts(stored(payload=doc))
    assert "facts_invalid" in str(error)
    assert "SECRET-ITEM-CONTENT" not in str(error)


def test_offer_from_declared_projects_every_block_and_stated_picture_fields() -> None:
    picture = drawn_picture(
        url=PICTURE_URL,
        kind="illustration",
        credit="Owned synthetic poster fixture",
        caption="Owned synthetic poster fixture, not a real event poster",
        aspect="4:5",
    )
    offer = offer_from_declared(
        stored(),
        source_key="harbour",
        priority=2,
        picture_facts=picture.facts,
        item_version_id="version-1",
    )
    assert offer.id.startswith("harbour_")
    assert offer.kind == "festival"
    assert offer.capabilities == ("ordered_rows", "start_times", "prose", "picture")
    assert offer.priority == 2
    assert offer.source_key == "harbour" and offer.item_id == "item-1"
    assert offer.item_version_id == "version-1"
    assert offer.published_at == "2027-06-01T09:00:00+00:00"
    facts = offer.facts
    assert facts.title == "Harbour Festival 2027"
    assert facts.meta == ("Harbourlight", "12-14 June")
    assert facts.deck == "Three days on the quay."
    assert facts.byline == "Harbour Festival"
    assert facts.reading_minutes == 3
    assert facts.body == ("First paragraph.", "Second paragraph.")
    assert facts.credits == ("Harbour Festival programme",)
    assert [row.title for row in facts.rows] == ["Opening concert", "Late set"]
    assert facts.rows_complete is True
    assert facts.zone == "Europe/London"
    assert [(event.id, event.venue, event.end) for event in facts.events] == [
        ("s1", "Quay Stage", "2027-06-12T19:30:00+01:00")
    ]
    assert (facts.caption, facts.credit, facts.alt) == (
        "Owned synthetic poster fixture, not a real event poster",
        "Owned synthetic poster fixture",
        "Abstract harbour poster",
    )
    assert offer.picture is not None
    assert offer.picture.url == PICTURE_URL and offer.picture.kind == "illustration"
    assert offer.picture.facts == picture.facts
    assert offer.credit == "Owned synthetic poster fixture"


def test_offer_capabilities_follow_the_present_blocks_not_json_order() -> None:
    doc = facts_payload()
    facts_block = doc["facts"]
    assert isinstance(facts_block, dict)
    del facts_block["ordered_rows"]
    del facts_block["picture"]
    doc["facts"] = dict(reversed(list(facts_block.items())))
    offer = offer_from_declared(stored(payload=doc), source_key="harbour")
    assert offer.capabilities == ("start_times", "prose")
    assert offer.facts.rows == () and offer.facts.rows_complete is False
    assert offer.picture is None
    assert [event.venue for event in offer.facts.events] == ["Quay Stage"]


def test_offer_projection_is_deterministic_and_refuses_bad_facts() -> None:
    first = offer_from_declared(stored(), source_key="harbour")
    second = offer_from_declared(
        stored(payload=copy.deepcopy(facts_payload())), source_key="harbour"
    )
    assert first.model_dump() == second.model_dump()
    bad = facts_payload()
    facts_block = bad["facts"]
    assert isinstance(facts_block, dict)
    facts_block["picture"]["url"] = "data:image/png;base64,AAAA"
    with pytest.raises(Exception) as error:
        offer_from_declared(stored(payload=bad), source_key="harbour")
    assert getattr(error.value, "code", "") == "facts_invalid"


def test_section_recipe_rebuild_carries_manifest_declarations(monkeypatch) -> None:
    from app.curated.contracts.edition_replay import (
        RecipeSection,
        RecipeSectionInput,
        RecipeSectionOffer,
        RecipeSource,
    )
    from app.services import section_recipe
    from thedailytea_sdk.manifest import PluginDeclarations

    offer = RecipeSectionOffer(
        id="offer-1",
        kind="video",
        capabilities=("prose",),
        item_id="item-1",
        item_version_id="version-1",
        source_id="source-1",
        content_hash="a" * 64,
        content_hash_version=1,
        version_digest="sha256:" + "b" * 64,
        material_kind="video@1",
    )
    source = RecipeSource(
        source_id="source-1",
        name="Harbour News",
        alias="harbour",
        priority=1,
        plugin_id="youtube",
    )
    section = RecipeSection(
        input=RecipeSectionInput(id="sessions", name="Sessions"),
        sources=(source,),
        offers=(offer,),
    )
    row = {
        "item_id": "item-1",
        "item_version_id": "version-1",
        "source_id": "source-1",
        "type": "video@1",
        "title": "T",
        "url": None,
        "canonical_url": None,
        "published_at": None,
        "first_seen_at": None,
        "payload": {},
        "content_hash": b"\x00" * 32,
        "content_hash_version": 1,
    }
    seen = []

    def capture(version, **_kwargs):
        seen.append(version)
        raise FactsError("stop")

    monkeypatch.setattr(section_recipe, "facts_with_memo", capture)
    declared = PluginDeclarations(
        behaviours=frozenset({"own_channel"}),
        facts_contract="facts@1",
        facts_capabilities=("prose",),
    )
    section_recipe.build_section_input(
        section, {"version-1": row}, declarations={"youtube": declared}
    )
    assert seen
    assert seen[0].plugin_id == "youtube"
    assert seen[0].behaviours == frozenset({"own_channel"})
    assert seen[0].facts_contract == "facts@1"
    assert seen[0].facts_capabilities == ("prose",)
