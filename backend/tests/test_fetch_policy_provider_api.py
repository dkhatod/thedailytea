"""Provider API/OAuth transport scope is robots-exempt; content scope is not."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from app.fetch import build_client
from app.fetch.client import rebuild_client
from app.fetch.scope import PROVIDER_API
from app.plugins.host import PluginHost
from app.plugins.sdk import FollowedArtist
from app.services.ingest import HostContext

PUBLIC = "93.184.215.14"
NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def provider_modules() -> dict[str, Any]:
    loaded, skipped = PluginHost(Path(__file__).resolve().parents[2] / "plugins").discover()
    assert skipped == []
    return {plugin.manifest.id: plugin.module for plugin in loaded}


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [PUBLIC])

    return resolve


async def test_safe_content_client_keeps_robots_on_non_api_paths_of_provider_hosts() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        raise AssertionError("a refused target was reached")

    resolver = _resolver({"api.spotify.com": [PUBLIC], "musicbrainz.org": [PUBLIC]})
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as client:
        spotify_page = await client.get("https://api.spotify.com/share/abc")
        musicbrainz_page = await client.get("https://musicbrainz.org/artist/radiohead")

    assert spotify_page.status_code == 403
    assert spotify_page.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"
    assert musicbrainz_page.status_code == 403
    assert musicbrainz_page.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"
    assert calls == [
        ("api.spotify.com", "/robots.txt"),
        ("musicbrainz.org", "/robots.txt"),
    ]


async def test_safe_content_client_exempts_provider_api_endpoints_used_by_plugins() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        if request.url.host == "api.spotify.com":
            return httpx.Response(200, json={"id": "u"})
        if request.url.host == "musicbrainz.org":
            return httpx.Response(200, json={"release-groups": []})
        if request.url.host == "api.listenbrainz.org":
            return httpx.Response(200, json={"payload": {"releases": []}})
        return httpx.Response(404)

    resolver = _resolver(
        {
            "api.spotify.com": [PUBLIC],
            "musicbrainz.org": [PUBLIC],
            "api.listenbrainz.org": [PUBLIC],
        }
    )
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as client:
        spotify = await client.get("https://api.spotify.com/v1/me")
        music = await client.get("https://musicbrainz.org/ws/2/release-group")
        listenbrainz = await client.get(
            "https://api.listenbrainz.org/1/explore/fresh-releases/", params={"days": "14"}
        )

    assert [spotify.status_code, music.status_code, listenbrainz.status_code] == [200, 200, 200]
    assert calls == [
        ("api.spotify.com", "/v1/me"),
        ("musicbrainz.org", "/ws/2/release-group"),
        ("api.listenbrainz.org", "/1/explore/fresh-releases/"),
    ]


async def test_safe_default_plugin_fetches_reach_provider_apis_under_disallow_all_robots(
    provider_modules: dict[str, Any],
) -> None:
    modules = provider_modules
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        if request.url.host == "api.spotify.com":
            assert request.url.path == "/v1/me"
            assert request.headers["authorization"] == "Bearer token"
            return httpx.Response(200, json={"id": "u"})
        if request.url.host == "api.listenbrainz.org":
            assert request.url.path == "/1/explore/fresh-releases/"
            return httpx.Response(200, json={"payload": {"releases": []}})
        if request.url.host == "musicbrainz.org":
            assert request.url.path == "/ws/2/release-group"
            return httpx.Response(200, json={"release-groups": []})
        raise AssertionError(request.url)

    resolver = _resolver(
        {
            "api.spotify.com": [PUBLIC],
            "musicbrainz.org": [PUBLIC],
            "api.listenbrainz.org": [PUBLIC],
        }
    )
    music = cast(Any, modules["music_releases"])
    original_pacer = music._MUSICBRAINZ_PACER
    music._MUSICBRAINZ_PACER = music._Pacer(0.0)
    try:
        async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as http:
            spotify_ctx = HostContext(http=http, now=lambda: NOW)
            spotify_result = await modules["spotify"]._get(spotify_ctx, "token", "/me", {})
            assert spotify_result == {"id": "u"}
            follow = FollowedArtist(mbid="a74b1b7f-71a5-4011-9441-d0b5e4122711", name="Radiohead")
            music_ctx = HostContext(http=http, now=lambda: NOW, follows=(follow,))
            music_result = await music.fetch(music_ctx, {"follows": "default"})
            assert music_result == []
    finally:
        music._MUSICBRAINZ_PACER = original_pacer
    assert ("api.spotify.com", "/v1/me") in calls
    assert ("api.listenbrainz.org", "/1/explore/fresh-releases/") in calls
    assert ("musicbrainz.org", "/ws/2/release-group") in calls
    assert all(path != "/robots.txt" for _host, path in calls)


async def test_provider_api_scope_exempts_spotify_oauth_and_api_from_robots() -> None:
    calls: list[tuple[str, str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        if request.url.path == "/api/token":
            return httpx.Response(200, json={"access_token": "t"})
        if request.url.path == "/v1/me":
            return httpx.Response(200, json={"id": "u"})
        return httpx.Response(404)

    resolver = _resolver({"accounts.spotify.com": [PUBLIC], "api.spotify.com": [PUBLIC]})
    async with build_client(
        inner=httpx.MockTransport(handler), resolver=resolver, scope=PROVIDER_API
    ) as client:
        token = await client.post(
            "https://accounts.spotify.com/api/token", data={"grant_type": "authorization_code"}
        )
        me = await client.get("https://api.spotify.com/v1/me")

    assert token.status_code == 200
    assert me.status_code == 200
    assert calls == [
        ("POST", "accounts.spotify.com", "/api/token"),
        ("GET", "api.spotify.com", "/v1/me"),
    ]


async def test_provider_api_scope_exempts_musicbrainz_from_robots() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /ws/2\nDisallow: /\n")
        return httpx.Response(200, json={"artists": []})

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver({"musicbrainz.org": [PUBLIC]}),
        scope=PROVIDER_API,
    ) as client:
        response = await client.get("https://musicbrainz.org/ws/2/artist/")

    assert response.status_code == 200
    assert calls == ["/ws/2/artist/"]


async def test_rebuild_client_for_provider_api_skips_robots() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        return httpx.Response(200, json={"access_token": "t"})

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver({"accounts.spotify.com": [PUBLIC]}),
        mode="safe",
    ) as content:
        api, owns = rebuild_client(content, mode="safe", scope=PROVIDER_API)
        try:
            assert owns is True
            response = await api.post("https://accounts.spotify.com/api/token")
        finally:
            if owns:
                await api.aclose()

    assert response.status_code == 200
    assert calls == ["/api/token"]
