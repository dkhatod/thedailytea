"""The generic adapter recognizes `type@version` pairs and refuses missing facts."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.curated.facts import FactsError, StoredVersion, build_facts

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)


def version(
    payload: dict[str, object],
    *,
    item_type: str = "article",
    schema_version: int = 1,
) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="a_new_plugin",
        type=item_type,
        schema_version=schema_version,
        payload=payload,
        url="https://market.example/listing/1",
        published_at=AT,
        outlet="Market",
    )


KIND_FACTS: dict[str, dict[str, object]] = {
    "article": {},
    "video": {},
    "event": {},
    "podcast": {},
    "track": {},
    "upcoming": {},
    "episode": {"series": "A show", "series_id": "show:1", "episode": 4, "of": 12, "watched": 3},
    "album": {"tracks": ["One", "Two"]},
}


@pytest.mark.parametrize(("item_type", "extra"), sorted(KIND_FACTS.items()))
def test_every_contract_kind_round_trips_when_its_required_facts_are_stated(
    item_type: str, extra: dict[str, object]
) -> None:
    facts = build_facts(version({"title": "A title", **extra}, item_type=item_type))
    assert (facts.generic, facts.kind) == (True, item_type)
    if item_type == "episode":
        assert (facts.series, facts.series_id, facts.episode, facts.of, facts.watched) == (
            "A show",
            "show:1",
            4,
            12,
            3,
        )
    if item_type == "album":
        assert facts.tracks == ["One", "Two"]


@pytest.mark.parametrize(
    ("payload", "missing"),
    [
        ({"series_id": "show:1", "episode": 4}, ("series",)),
        ({"series": "A show", "episode": 4}, ("series_id",)),
        ({"series": "A show", "series_id": "show:1"}, ("episode",)),
        ({"series": "A show", "series_id": "show:1", "episode": 0}, ("episode",)),
        ({}, ("series", "series_id", "episode")),
    ],
)
def test_an_episode_missing_required_facts_is_refused_by_facet(
    payload: dict[str, object], missing: tuple[str, ...]
) -> None:
    with pytest.raises(FactsError) as caught:
        build_facts(version({"title": "A show", **payload}, item_type="episode"))
    assert caught.value.facets == missing


def test_an_album_missing_tracks_is_refused_by_facet() -> None:
    with pytest.raises(FactsError) as caught:
        build_facts(version({"title": "Salt Year"}, item_type="album"))
    assert caught.value.facets == ("tracks",)


@pytest.mark.parametrize(
    ("item_type", "payload"),
    [
        ("episode", {"title": "A show", "series": "A show", "series_id": "s1", "episode": 2}),
        ("article", {"title": "A title"}),
        ("album", {"title": "Salt Year", "tracks": ["One"]}),
    ],
)
def test_a_known_kind_at_an_unsupported_version_is_refused_by_version_facet(
    item_type: str, payload: dict[str, object]
) -> None:
    with pytest.raises(FactsError) as caught:
        build_facts(version(payload, item_type=item_type, schema_version=2))
    assert caught.value.facets == ("schema_version",)


def test_an_unknown_type_at_any_version_keeps_the_open_article_envelope() -> None:
    facts = build_facts(
        version({"title": "A parcel"}, item_type="package_delivery", schema_version=7)
    )
    assert (facts.kind, facts.generic) == ("article", True)


def test_an_album_states_a_duration_as_listening_minutes() -> None:
    facts = build_facts(
        version(
            {
                "title": "Salt Year",
                "tracks": ["One"],
                "length_hint": {"kind": "duration", "value": 1800},
            },
            item_type="album",
        )
    )
    assert facts.length is not None
    assert (facts.length.value, facts.length.unit) == (30, "listen")
