from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import httpx
import pytest

from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from thedailytea_sdk.sdk import FollowedArtist, TypedFailure

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "concerts"
ATTRACTIONS = json.loads((FIXTURES / "ticketmaster_attractions.json").read_text())
EVENTS = json.loads((FIXTURES / "ticketmaster_events.json").read_text())
NOW = dt.datetime(2026, 12, 25, 12, 0, tzinfo=dt.UTC)
SECRET = "tm-secret-xyz-123"
FOLLOW = FollowedArtist(mbid="a74b1b7f-71a5-4011-9441-d0b5e4122711", name="Radiohead")


@pytest.fixture(scope="module")
def concerts():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "concerts")


def handler(requests: list[httpx.Request] | None = None):
    def handle(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        if request.url.path.endswith("/attractions.json"):
            return httpx.Response(200, json=ATTRACTIONS)
        if request.url.path.endswith("/events.json"):
            return httpx.Response(200, json=EVENTS)
        return httpx.Response(404, json={})

    return handle


def ctx(handler_fn, *, follows=(FOLLOW,), state=None):
    return HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler_fn)),
        state={} if state is None else state,
        now=lambda: NOW,
        follows=tuple(follows),
    )


def test_manifest_declares_consume_follows_and_follows_watch(concerts) -> None:
    m = concerts.manifest
    assert m.consume_follows is True
    assert m.sdk.startswith(">=1.7")
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(m.config_schema)
    assert validator.is_valid({"watch": "follows:artists"})
    assert validator.is_valid({"watch": "follows:artists", "max_artists": 3})
    assert not validator.is_valid({"watch": "follows:artists", "max_artists": 51})
    assert not validator.is_valid({"watch": "follows:everything"})


async def test_follows_watch_requires_optional_key_and_empty_follows_is_empty(concerts) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    no_key = await concerts.module.fetch(ctx(fail), {"watch": "follows:artists"})
    assert isinstance(no_key, TypedFailure) and no_key.kind == "auth_required"
    empty = await concerts.module.fetch(
        ctx(fail, follows=()), {"watch": "follows:artists", "api_key": SECRET}
    )
    assert empty == []


async def test_follows_watch_maps_events_from_injected_follows(concerts) -> None:
    requests: list[httpx.Request] = []
    result = await concerts.module.fetch(
        ctx(handler(requests)), {"watch": "follows:artists", "api_key": SECRET}
    )
    assert isinstance(result, list), result
    assert result
    assert all(item["type"] == "event" for item in result)
    assert requests
    assert requests[0].url.path.endswith("/attractions.json")
    assert requests[0].url.params["keyword"] == "Radiohead"
    assert requests[0].url.params["apikey"] == SECRET
    assert all(SECRET not in str(item) for item in result)
    assert all(item["payload"]["artist"]["provider"] == "ticketmaster" for item in result)


async def test_follows_watch_skips_ambiguous_names_and_bounds_max_artists(concerts) -> None:
    attractions = {
        "_embedded": {
            "attractions": [
                {"id": "A1", "name": "Same"},
                {"id": "A2", "name": "Same"},
            ]
        }
    }
    calls: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path.endswith("/attractions.json"):
            return httpx.Response(200, json=attractions)
        return httpx.Response(200, json={"_embedded": {"events": []}})

    follows = (
        FollowedArtist(mbid="a74b1b7f-71a5-4011-9441-d0b5e4122711", name="Same"),
        FollowedArtist(mbid="b1392450-e666-3926-a536-22c65f834433", name="Second"),
    )
    result = await concerts.module.fetch(
        ctx(handle, follows=follows),
        {"watch": "follows:artists", "api_key": SECRET, "max_artists": 1},
    )
    assert result == []
    assert calls == ["/discovery/v2/attractions.json"]
