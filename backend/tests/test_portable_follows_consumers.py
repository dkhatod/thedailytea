from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import httpx

from app.core.music_follows import (
    ArtistSnapshot,
    MusicFollows,
    followed_artists,
    merge_follows,
)
from app.plugins.host import LoadedPlugin, PluginHost
from app.services.ingest import HostContext
from app.services.music_follows import resolve_import
from app.services.musicbrainz import ArtistCandidate, ArtistRecord
from thedailytea_sdk.sdk import FollowedArtist

REPO_ROOT = Path(__file__).resolve().parents[2]
CONCERTS = Path(__file__).parent / "fixtures" / "concerts"
NOW = dt.datetime(2026, 12, 25, 12, 0, tzinfo=dt.UTC)
MBID = "a74b1b7f-71a5-4011-9441-d0b5e4122711"
OTHER = "b1392450-e666-3926-a536-22c65f834433"
RG = "11111111-1111-4111-8111-111111111111"
ATTRACTIONS = json.loads((CONCERTS / "ticketmaster_attractions.json").read_text())
EVENTS = json.loads((CONCERTS / "ticketmaster_events.json").read_text())


class FakeMusicBrainz:
    async def search_artists(self, name: str, *, limit: int = 5):
        return (
            ArtistCandidate(MBID, "Radiohead", "", "Group", "GB", "1985", 100),
            ArtistCandidate(OTHER, "Radiohead", "person", "Person", "", "", 90),
        )

    async def lookup_artist(self, mbid: str):
        return ArtistRecord(
            mbid=mbid,
            name="Radiohead" if mbid == MBID else "Other",
            disambiguation="",
            artist_type="Group",
            country="GB",
            begin="1985",
        )


class FixtureAdapter:
    async def imported(self) -> list[ArtistSnapshot]:
        return [ArtistSnapshot(MBID, "Radiohead", "")]


async def canonical_rows(format: str) -> MusicFollows:
    client = FakeMusicBrainz()
    if format == "fixture":
        additions = await FixtureAdapter().imported()
    else:
        text = "Radiohead" if format == "text" else "name,mbid\nRadiohead,\n"
        rows = await resolve_import(text, format, client=client)
        selected = rows[0].candidates[0]
        record = await client.lookup_artist(selected.mbid)
        assert record is not None
        additions = [ArtistSnapshot(record.mbid, record.name, record.disambiguation)]
    return merge_follows(
        MusicFollows(), additions, added_via="manual", added_at="2026-12-25T04:00:00+00:00"
    )


def plugins() -> tuple[LoadedPlugin, LoadedPlugin]:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    by_id = {p.manifest.id: p for p in loaded}
    return by_id["music_releases"], by_id["concerts"]


async def run_both(rows: MusicFollows) -> tuple[list[Any], list[Any]]:
    follows = tuple(
        FollowedArtist(mbid=mbid, name=name, disambiguation=disambiguation)
        for mbid, name, disambiguation in followed_artists(rows)
    )
    releases_plugin, concerts_plugin = plugins()

    def releases_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.listenbrainz.org":
            return httpx.Response(
                200,
                json={
                    "payload": {
                        "releases": [
                            {
                                "release_name": "In Rainbows",
                                "artist_credit_name": "Radiohead",
                                "artist_mbids": [MBID],
                                "release_group_mbid": RG,
                                "release_date": "2026-12-20",
                                "release_group_primary_type": "Album",
                            }
                        ]
                    }
                },
            )
        return httpx.Response(200, json={"release-groups": []})

    def concerts_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/attractions.json"):
            return httpx.Response(200, json=ATTRACTIONS)
        return httpx.Response(200, json=EVENTS)

    releases_ctx = HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(releases_handler)),
        now=lambda: NOW,
        follows=follows,
    )
    concerts_ctx = HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(concerts_handler)),
        now=lambda: NOW,
        follows=follows,
    )
    releases = await releases_plugin.module.fetch(releases_ctx, {"follows": "default"})
    events = await concerts_plugin.module.fetch(
        concerts_ctx, {"watch": "follows:artists", "api_key": "fixture-key"}
    )
    assert isinstance(releases, list)
    assert isinstance(events, list)
    return releases, events


async def test_text_csv_and_fake_adapter_produce_identical_rows_and_consumer_outputs() -> None:
    text_rows = await canonical_rows("text")
    csv_rows = await canonical_rows("csv")
    fixture_rows = await canonical_rows("fixture")
    assert text_rows == csv_rows == fixture_rows
    text_out = await run_both(text_rows)
    assert await run_both(csv_rows) == text_out
    assert await run_both(fixture_rows) == text_out
    assert text_out[0] and text_out[1]


def test_consumers_never_branch_on_adapter_provenance_or_provider() -> None:
    host_files = [
        "backend/thedailytea_sdk/sdk.py",
        "backend/thedailytea_sdk/manifest.py",
        "backend/app/services/ingest.py",
        "backend/app/services/ingest_context.py",
        "backend/app/services/music_follows.py",
        "backend/app/core/music_follows.py",
        "backend/app/curated/facts/adapters/music_releases.py",
    ]
    for relative in host_files:
        text = (REPO_ROOT / relative).read_text(encoding="utf-8").lower()
        assert "spotify" not in text, relative
        assert "apple" not in text, relative
    consumer_files = [
        "plugins/music_releases/music_releases/__init__.py",
        "plugins/concerts/concerts/__init__.py",
        "plugins/concerts/concerts/ticketmaster.py",
    ]
    for relative in consumer_files:
        text = (REPO_ROOT / relative).read_text(encoding="utf-8")
        assert "added_via" not in text, relative
        assert "spotify" not in text.lower(), relative
        assert "apple" not in text.lower(), relative
    assert (
        "ctx.follows"
        in (REPO_ROOT / "plugins/music_releases/music_releases/__init__.py").read_text()
    )
    assert "ctx.follows" in (REPO_ROOT / "plugins/concerts/concerts/__init__.py").read_text()
