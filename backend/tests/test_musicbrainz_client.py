from __future__ import annotations

import httpx
import pytest

from app.services.musicbrainz import (
    MusicBrainzClient,
    MusicBrainzPacer,
    MusicBrainzUnavailableError,
)

MBID = "a74b1b7f-71a5-4011-9441-d0b5e4122711"
OTHER = "b1392450-e666-3926-a536-22c65f834433"


def client_with(handler, *, user_agent: str = "TeaTest/1.0 (test@example.test)", interval=0.0):
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="https://musicbrainz.org"
    )
    pacer = MusicBrainzPacer(interval)
    return MusicBrainzClient(http=http, user_agent=user_agent, pacer=pacer)


async def test_search_maps_candidates_and_sends_user_agent() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.headers["user-agent"] == "TeaTest/1.0 (test@example.test)"
        assert request.url.path == "/ws/2/artist/"
        assert request.url.params["query"] == 'artist:"Radiohead"'
        assert request.url.params["limit"] == "5"
        return httpx.Response(
            200,
            json={
                "artists": [
                    {
                        "id": MBID,
                        "name": "Radiohead",
                        "disambiguation": "UK rock band",
                        "type": "Group",
                        "country": "GB",
                        "life-span": {"begin": "1985"},
                        "score": 100,
                    },
                    {"id": OTHER, "name": "Radiohead", "type": "Person", "score": 90},
                ]
            },
        )

    client = client_with(handler)
    candidates = await client.search_artists("Radiohead")
    assert len(candidates) == 2
    assert candidates[0].mbid == MBID
    assert candidates[0].name == "Radiohead"
    assert candidates[0].disambiguation == "UK rock band"
    assert candidates[0].artist_type == "Group"
    assert candidates[0].country == "GB"
    assert candidates[0].begin == "1985"
    assert candidates[0].score == 100
    await client._http.aclose()


async def test_search_returns_every_candidate_without_picking() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "artists": [
                    {"id": MBID, "name": "Same Name", "type": "Group", "score": 100},
                    {"id": OTHER, "name": "Same Name", "type": "Person", "score": 100},
                ]
            },
        )

    client = client_with(handler)
    candidates = await client.search_artists("Same Name")
    assert [c.mbid for c in candidates] == [MBID, OTHER]
    await client._http.aclose()


async def test_lookup_returns_canonical_redirect_target_and_handles_not_found() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/" + OTHER):
            return httpx.Response(
                200,
                json={
                    "id": MBID,
                    "name": "Radiohead",
                    "disambiguation": "",
                    "type": "Group",
                    "country": "GB",
                    "life-span": {"begin": "1985"},
                },
            )
        return httpx.Response(404, json={"error": "Not Found"})

    client = client_with(handler)
    record = await client.lookup_artist(OTHER)
    assert record is not None
    assert record.mbid == MBID
    assert record.name == "Radiohead"
    assert await client.lookup_artist("00000000-0000-4000-8000-000000000000") is None
    await client._http.aclose()


async def test_provider_failures_are_typed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="busy")

    client = client_with(handler)
    with pytest.raises(MusicBrainzUnavailableError):
        await client.search_artists("Radiohead")
    with pytest.raises(MusicBrainzUnavailableError):
        await client.lookup_artist(MBID)
    await client._http.aclose()


async def test_pacer_waits_one_second_between_requests() -> None:
    now = {"t": 100.0}
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        now["t"] += delay

    pacer = MusicBrainzPacer(1.0, monotonic=lambda: now["t"], sleep=fake_sleep)
    await pacer.wait()
    assert sleeps == []
    now["t"] += 0.25
    await pacer.wait()
    assert sleeps == [0.75]
    await pacer.wait()
    assert sleeps == [0.75, 1.0]
