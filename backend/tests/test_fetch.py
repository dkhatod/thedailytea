"""The shared fetch layer's guard (docs/plugins.md §5). No real network."""

from __future__ import annotations

import gzip

import httpx2 as httpx
import pytest

from app.fetch import (
    BlockedDestinationError,
    ResponseTooLargeError,
    build_client,
    is_public_address,
)

PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table[host]

    return resolve


@pytest.mark.parametrize(
    ("address", "public"),
    [
        (PUBLIC, True),
        ("127.0.0.1", False),
        ("10.1.2.3", False),
        ("172.16.0.1", False),
        ("192.168.1.1", False),
        ("169.254.169.254", False),  # cloud metadata
        ("0.0.0.0", False),  # noqa: S104 - an address under test, not a bind
        ("::1", False),
        ("fe80::1", False),
        ("::ffff:127.0.0.1", False),
        ("224.0.0.1", False),
        ("not-an-ip", False),
    ],
)
def test_is_public_address(address: str, public: bool) -> None:
    assert is_public_address(address) is public


async def test_public_host_is_fetched() -> None:
    inner = httpx.MockTransport(lambda r: httpx.Response(200, text="ok"))
    async with build_client(inner=inner, resolver=_resolver({"feed.test": [PUBLIC]})) as c:
        response = await c.get("https://feed.test/feed")
    assert response.text == "ok"


async def test_private_host_is_blocked_before_any_request() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    resolver = _resolver({"internal.test": ["10.0.0.5"]})
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("https://internal.test/")
    assert calls == []


async def test_a_name_with_any_private_address_is_blocked() -> None:
    inner = httpx.MockTransport(lambda r: httpx.Response(200))
    resolver = _resolver({"mixed.test": [PUBLIC, "127.0.0.1"]})
    async with build_client(inner=inner, resolver=resolver) as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("https://mixed.test/")


async def test_redirect_to_a_private_host_is_blocked() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "feed.test":
            return httpx.Response(302, headers={"Location": "http://metadata.test/latest"})
        return httpx.Response(200, text="secret")

    resolver = _resolver({"feed.test": [PUBLIC], "metadata.test": ["169.254.169.254"]})
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("https://feed.test/feed")


async def test_body_over_the_cap_is_refused() -> None:
    inner = httpx.MockTransport(lambda r: httpx.Response(200, content=b"x" * 2048))
    resolver = _resolver({"feed.test": [PUBLIC]})
    async with build_client(inner=inner, resolver=resolver, max_bytes=1024) as c:
        with pytest.raises(ResponseTooLargeError):
            await c.get("https://feed.test/feed")


async def test_the_cap_counts_decompressed_bytes() -> None:
    bomb = gzip.compress(b"x" * 4096)
    inner = httpx.MockTransport(
        lambda r: httpx.Response(200, content=bomb, headers={"Content-Encoding": "gzip"})
    )
    resolver = _resolver({"feed.test": [PUBLIC]})
    async with build_client(inner=inner, resolver=resolver, max_bytes=1024) as c:
        with pytest.raises(ResponseTooLargeError):
            await c.get("https://feed.test/feed")


async def test_gzip_body_arrives_decoded() -> None:
    inner = httpx.MockTransport(
        lambda r: httpx.Response(
            200, content=gzip.compress(b"<rss/>"), headers={"Content-Encoding": "gzip"}
        )
    )
    async with build_client(inner=inner, resolver=_resolver({"feed.test": [PUBLIC]})) as c:
        response = await c.get("https://feed.test/feed")
    assert response.content == b"<rss/>"
