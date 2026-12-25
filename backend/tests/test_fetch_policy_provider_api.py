"""Provider API/OAuth transport scope is robots-exempt; content scope is not."""

from __future__ import annotations

import httpx

from app.fetch import build_client
from app.fetch.client import rebuild_client
from app.fetch.scope import PROVIDER_API

PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [PUBLIC])

    return resolve


async def test_safe_content_client_still_enforces_provider_robots_disallow() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        raise AssertionError("a refused target was reached")

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"api.spotify.com": [PUBLIC]})
    ) as client:
        response = await client.get("https://api.spotify.com/v1/me")

    assert response.status_code == 403
    assert response.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"
    assert calls == [("api.spotify.com", "/robots.txt")]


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
