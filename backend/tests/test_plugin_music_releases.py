from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from jsonschema import Draft202012Validator

from app.curated.facts import build_facts
from app.curated.facts.adapter_types import StoredVersion
from app.curated.facts.adapters import ADAPTERS
from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from thedailytea_sdk.sdk import FollowedArtist, TypedFailure

REPO_ROOT = Path(__file__).resolve().parents[2]
NOW = dt.datetime(2026, 12, 25, 12, 0, tzinfo=dt.UTC)
FOLLOW = FollowedArtist(mbid="a74b1b7f-71a5-4011-9441-d0b5e4122711", name="Radiohead")
OTHER = FollowedArtist(mbid="b1392450-e666-3926-a536-22c65f834433", name="Other")
RG_ONE = "11111111-1111-4111-8111-111111111111"
RG_TWO = "22222222-2222-4222-8222-222222222222"
RG_THREE = "33333333-3333-4333-8333-333333333333"
RG_FOUR = "44444444-4444-4444-8444-444444444444"
RG_DUP = "55555555-5555-4555-8555-555555555555"


@pytest.fixture(scope="module")
def plugin():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    found = next(p for p in loaded if p.manifest.id == "music_releases")
    module = cast(Any, found.module)
    module._MUSICBRAINZ_PACER = module._Pacer(0.0)
    return found


def config(**extra: Any) -> dict[str, Any]:
    return {"follows": "default", **extra}


def ctx(handler, *, follows=(FOLLOW,), state=None):
    return HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        state={} if state is None else state,
        now=lambda: NOW,
        follows=tuple(follows),
    )


def listenbrainz_releases() -> dict[str, Any]:
    return {
        "payload": {
            "releases": [
                {
                    "release_name": "A Moon Shaped Pool",
                    "artist_credit_name": "Radiohead",
                    "artist_mbids": [FOLLOW.mbid],
                    "release_group_mbid": RG_ONE,
                    "release_mbid": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                    "release_date": "2026-12-20",
                    "release_group_primary_type": "Album",
                },
                {
                    "release_name": "Not Followed",
                    "artist_credit_name": "Other",
                    "artist_mbids": [OTHER.mbid],
                    "release_group_mbid": RG_TWO,
                    "release_date": "2026-12-20",
                    "release_group_primary_type": "Album",
                },
                {
                    "release_name": "Undated",
                    "artist_credit_name": "Radiohead",
                    "artist_mbids": [FOLLOW.mbid],
                    "release_group_mbid": RG_THREE,
                    "release_date": "",
                    "release_group_primary_type": "Album",
                },
                {
                    "release_name": "A Single",
                    "artist_credit_name": "Radiohead",
                    "artist_mbids": [FOLLOW.mbid],
                    "release_group_mbid": RG_DUP,
                    "release_date": "2026-12-21",
                    "release_group_primary_type": "Single",
                },
            ]
        }
    }


def musicbrainz_groups() -> dict[str, Any]:
    return {
        "release-groups": [
            {
                "id": RG_TWO,
                "title": "Kid A",
                "primary-type": "Album",
                "secondary-types": [],
                "first-release-date": "2000-10-02",
                "artist-credit": [
                    {"name": "Radiohead", "artist": {"id": FOLLOW.mbid, "name": "Radiohead"}}
                ],
            },
            {
                "id": RG_DUP,
                "title": "Duplicate Single",
                "primary-type": "Single",
                "secondary-types": [],
                "first-release-date": "2026-12-21",
                "artist-credit": [{"name": "Radiohead", "artist": {"id": FOLLOW.mbid}}],
            },
            {
                "id": RG_FOUR,
                "title": "A Broadcast",
                "primary-type": "Broadcast",
                "secondary-types": [],
                "first-release-date": "2026-12-20",
                "artist-credit": [{"name": "Radiohead", "artist": {"id": FOLLOW.mbid}}],
            },
        ]
    }


def handler(requests: list[httpx.Request] | None = None):
    def handle(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        if request.url.host == "api.listenbrainz.org":
            assert request.url.path == "/1/explore/fresh-releases/"
            assert request.url.params["days"] == "14"
            assert request.headers["user-agent"].startswith("TheDailyTea/")
            assert "apikey" not in request.url.params
            return httpx.Response(200, json=listenbrainz_releases())
        if request.url.host == "musicbrainz.org":
            assert request.url.path == "/ws/2/release-group"
            assert request.url.params["artist"] == FOLLOW.mbid
            assert request.headers["user-agent"].startswith("TheDailyTea/")
            assert "apikey" not in request.url.params
            return httpx.Response(200, json=musicbrainz_groups())
        raise AssertionError(request.url)

    return handle


def test_manifest_materials_and_config_schema(plugin) -> None:
    m = plugin.manifest
    assert m.id == "music_releases"
    assert m.produces == ("album@1",)
    assert m.data_class == "public"
    assert m.consume_follows is True
    assert m.sdk.startswith(">=1.7")
    schema = cast(dict[str, Any], m.config_schema)
    assert schema["properties"]["follows"]["readOnly"] is True
    assert schema["properties"]["follows"]["default"] == "default"
    validator = Draft202012Validator(schema)
    assert validator.is_valid(config())
    assert validator.is_valid(
        config(fresh_days=7, max_artists=10, include_types=["album"], limit=5)
    )
    assert not validator.is_valid(config(fresh_days=0))
    assert not validator.is_valid(config(max_artists=201))
    assert not validator.is_valid(config(include_types=[]))
    assert not validator.is_valid(config(include_types=["broadcast"]))
    assert not validator.is_valid(config(api_key="forbidden"))
    materials = json.loads((REPO_ROOT / "plugins/music_releases/materials.json").read_text())
    assert materials == {"schema": 1, "materials": {"album": ["deck"]}}


async def test_fetch_intersects_follows_dedupes_and_maps_minimal_album_items(plugin) -> None:
    requests: list[httpx.Request] = []
    result = await plugin.module.fetch(ctx(handler(requests)), config())
    assert isinstance(result, list), result
    by_id = {item["external_id"]: item for item in result}
    assert set(by_id) == {RG_ONE, RG_TWO, RG_DUP}
    one = by_id[RG_ONE]
    assert one["type"] == "album" and one["schema_version"] == 1
    assert one["title"] == "A Moon Shaped Pool"
    assert one["url"] == f"https://musicbrainz.org/release-group/{RG_ONE}"
    assert one["published_at"] == dt.datetime(2026, 12, 20, tzinfo=dt.UTC)
    assert one["payload"] == {
        "artist": "Radiohead",
        "artist_mbids": [FOLLOW.mbid],
        "release_group_mbid": RG_ONE,
        "release_mbid": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "primary_type": "Album",
        "secondary_types": [],
        "release_date": "2026-12-20",
        "source_name": "ListenBrainz",
        "open_at": "source",
    }
    two = by_id[RG_TWO]
    assert two["title"] == "Kid A"
    assert two["published_at"] == dt.datetime(2000, 10, 2, tzinfo=dt.UTC)
    assert two["payload"]["first_release_date"] == "2000-10-02"
    assert two["payload"]["source_name"] == "MusicBrainz"
    assert two["payload"]["artist_mbids"] == [FOLLOW.mbid]
    dup = by_id[RG_DUP]
    assert dup["title"] == "A Single"
    assert dup["payload"]["primary_type"] == "Single"
    assert len(requests) == 2
    assert all("apikey" not in r.url.params for r in requests)


async def test_fetch_respects_include_types_and_limit(plugin) -> None:
    result = await plugin.module.fetch(ctx(handler()), config(include_types=["single"], limit=10))
    assert isinstance(result, list)
    assert [item["external_id"] for item in result] == [RG_DUP]


async def test_fetch_skips_undated_and_wrong_type_items(plugin) -> None:
    def bad(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.listenbrainz.org":
            return httpx.Response(200, json={"payload": {"releases": []}})
        return httpx.Response(
            200, json={"release-groups": musicbrainz_groups()["release-groups"][2:]}
        )

    result = await plugin.module.fetch(ctx(bad), config(include_types=["album"]))
    assert result == []


async def test_fetch_empty_follows_makes_no_requests(plugin) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no network expected")

    result = await plugin.module.fetch(ctx(fail, follows=()), config())
    assert result == []


async def test_fetch_cursor_bounds_artists_per_run(plugin) -> None:
    follows = (
        FollowedArtist(mbid=FOLLOW.mbid, name="Radiohead"),
        FollowedArtist(mbid="c1392450-e666-3926-a536-22c65f834433", name="Second"),
        FollowedArtist(mbid="d1392450-e666-3926-a536-22c65f834433", name="Third"),
    )
    calls: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.listenbrainz.org":
            return httpx.Response(200, json={"payload": {"releases": []}})
        calls.append(request.url.params["artist"])
        return httpx.Response(200, json={"release-groups": []})

    state: dict[str, object] = {}
    first = await plugin.module.fetch(
        ctx(handle, follows=follows, state=state), config(max_artists=2)
    )
    assert first == []
    assert calls == [follows[0].mbid, follows[1].mbid]
    assert state["cursor"] == 2
    calls.clear()
    second = await plugin.module.fetch(
        ctx(handle, follows=follows, state=state), config(max_artists=2)
    )
    assert second == []
    assert calls == [follows[2].mbid]
    assert state["cursor"] == 0


async def test_fetch_degrades_when_listenbrainz_unavailable(plugin) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.listenbrainz.org":
            return httpx.Response(503, text="down")
        return httpx.Response(
            200, json={"release-groups": musicbrainz_groups()["release-groups"][:1]}
        )

    result = await plugin.module.fetch(ctx(handle), config())
    assert isinstance(result, list)
    assert [item["external_id"] for item in result] == [RG_TWO]


async def test_bad_config_is_typed_failure(plugin) -> None:
    result = await plugin.module.fetch(ctx(handler()), {"follows": "default", "fresh_days": "x"})
    assert isinstance(result, TypedFailure) and result.kind == "schema_violation"


def test_facts_adapter_states_album_kind_creator_and_deck() -> None:
    assert "music_releases" in ADAPTERS
    version = StoredVersion(
        item_id="i",
        version_id="v",
        source_id="s",
        plugin_id="music_releases",
        type="album",
        title="A Moon Shaped Pool",
        url=f"https://musicbrainz.org/release-group/{RG_ONE}",
        published_at=dt.datetime(2026, 12, 20, tzinfo=dt.UTC),
        payload={
            "artist": "Radiohead",
            "primary_type": "Album",
            "secondary_types": ["Live"],
            "release_date": "2026-12-20",
            "source_name": "ListenBrainz",
        },
        outlet="Album list",
    )
    facts = build_facts(version)
    assert facts.kind == "article"
    assert facts.shape == "listing"
    assert facts.generic is False
    assert facts.creator.name == "Radiohead"
    assert facts.deck == "Album · Live · 2026-12-20"
    assert facts.when is not None and facts.when.at == dt.datetime(2026, 12, 20, tzinfo=dt.UTC)
    assert facts.length is None


async def test_musicbrainz_pacer_keeps_one_second_between_calls(plugin) -> None:
    module = plugin.module
    assert module.MUSICBRAINZ_INTERVAL_S == 1.0
    now = {"t": 50.0}
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        now["t"] += delay

    pacer = module._Pacer(1.0, monotonic=lambda: now["t"], sleep=fake_sleep)
    await pacer.wait()
    assert sleeps == []
    now["t"] += 0.4
    await pacer.wait()
    assert sleeps == pytest.approx([0.6])
