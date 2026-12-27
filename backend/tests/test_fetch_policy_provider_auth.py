"""provider_api_http (the plugin token-refresh path) skips robots on one call."""

from __future__ import annotations

import httpx

from app.fetch import build_client
from app.fetch.client import provider_api_http

PUBLIC = "93.184.215.14"


async def test_provider_api_http_rebuilds_a_robots_exempt_call() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        return httpx.Response(200, json={"access_token": "t"})

    async def resolver(host: str, port: int) -> list[str]:
        return [PUBLIC]

    async with (
        build_client(inner=httpx.MockTransport(handler), resolver=resolver, mode="safe") as content,
        provider_api_http(content) as api,
    ):
        response = await api.post("https://accounts.spotify.com/api/token")

    assert response.status_code == 200
    assert calls == ["/api/token"]
