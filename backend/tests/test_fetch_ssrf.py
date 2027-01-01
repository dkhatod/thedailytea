"""SSRF hardening regressions for the shared fetch layer. No external network."""

from __future__ import annotations

import asyncio
import socket
from typing import cast

import httpcore
import httpx
import pytest

from app.fetch import (
    BlockedDestinationError,
    PinnedNetworkBackend,
    build_client,
)

PUBLIC = "93.184.215.14"


class _RecordingBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, seen: list[tuple[str, int]]) -> None:
        self.seen = seen

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,  # noqa: ASYNC109
        local_address: str | None = None,
        socket_options: object = None,
    ) -> httpcore.AsyncNetworkStream:
        self.seen.append((host, port))
        return cast(httpcore.AsyncNetworkStream, object())

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,  # noqa: ASYNC109
        socket_options: object = None,
    ) -> httpcore.AsyncNetworkStream:
        raise AssertionError("unix socket not expected")

    async def sleep(self, seconds: float) -> None:
        raise AssertionError("sleep not expected")


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table[host]

    return resolve


async def test_redirect_chain_through_public_hosts_is_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "feed.test":
            return httpx.Response(302, headers={"Location": "https://cdn.test/page"})
        return httpx.Response(200, text="ok")

    resolver = _resolver({"feed.test": [PUBLIC], "cdn.test": [PUBLIC]})
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as c:
        response = await c.get("https://feed.test/feed")
    assert response.text == "ok"


async def test_credentials_in_the_url_do_not_bypass_the_guard() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    resolver = _resolver(
        {
            "internal.test": ["10.0.0.5"],
            "169.254.169.254": ["169.254.169.254"],
        }
    )
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("http://user:pass@internal.test/")
        with pytest.raises(BlockedDestinationError):
            await c.get("http://public.test@169.254.169.254/latest/meta-data/")
    assert calls == []


async def test_a_disallowed_scheme_is_blocked_before_any_request() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    async with build_client(inner=httpx.MockTransport(handler)) as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("ftp://feed.test/feed")
    assert calls == []


async def test_ipv4_mapped_ipv6_private_and_public_addresses() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        calls.append(request)
        return httpx.Response(200, text="ok")

    resolver = _resolver(
        {
            "blocked.test": ["::ffff:169.254.169.254"],
            "allowed.test": ["::ffff:" + PUBLIC],
        }
    )
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("http://blocked.test/")
        response = await c.get("http://allowed.test/")
    assert response.text == "ok"
    assert [request.url.host for request in calls] == ["allowed.test"]


async def test_dns_failure_is_a_connect_error_before_any_request() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200)

    async def unresolvable(host: str, port: int) -> list[str]:
        raise OSError("no such host")

    async with build_client(inner=httpx.MockTransport(handler), resolver=unresolvable) as c:
        with pytest.raises(httpx.ConnectError):
            await c.get("https://missing.test/")
    assert calls == []


async def test_default_client_blocks_loopback_and_metadata_without_a_mock() -> None:
    async with build_client() as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("http://127.0.0.1/")
        with pytest.raises(BlockedDestinationError):
            await c.get("http://169.254.169.254/latest/meta-data/")
        with pytest.raises(BlockedDestinationError):
            await c.get("http://[::1]/")


async def test_pinned_backend_connects_to_the_validated_address() -> None:
    seen: list[tuple[str, int]] = []
    resolver = _resolver({"feed.test": [PUBLIC, "2606:2800:220:1:248:1893:25c8:1946"]})
    backend = PinnedNetworkBackend(resolver, inner=_RecordingBackend(seen))
    await backend.connect_tcp("feed.test", 8443, timeout=1.0)
    assert seen == [(PUBLIC, 8443)]


async def test_pinned_backend_rejects_a_rebound_private_answer() -> None:
    seen: list[tuple[str, int]] = []
    backend = PinnedNetworkBackend(
        _resolver({"feed.test": ["127.0.0.1"]}), inner=_RecordingBackend(seen)
    )
    with pytest.raises(BlockedDestinationError):
        await backend.connect_tcp("feed.test", 443, timeout=1.0)
    assert seen == []


async def test_dns_rebinding_between_check_and_connect_cannot_reach_loopback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hits: list[str] = []

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read(1024)
        hits.append("hit")
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    answers = iter([PUBLIC, "127.0.0.1"])
    loop = asyncio.get_running_loop()
    real_getaddrinfo = loop.getaddrinfo

    async def fake_getaddrinfo(host, service_port, *args, **kwargs):
        name = host.decode() if isinstance(host, bytes) else host
        if name == "rebind.test":
            address = next(answers, "127.0.0.1")
            return [
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    socket.IPPROTO_TCP,
                    "",
                    (address, service_port),
                )
            ]
        return await real_getaddrinfo(host, service_port, *args, **kwargs)

    monkeypatch.setattr(loop, "getaddrinfo", fake_getaddrinfo)
    try:
        async with build_client() as c:
            with pytest.raises(BlockedDestinationError):
                await c.get(f"http://rebind.test:{port}/")
    finally:
        server.close()
        await server.wait_closed()
    assert hits == []


async def test_redirect_to_a_disallowed_scheme_is_blocked() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.host == "feed.test":
            return httpx.Response(302, headers={"Location": "ftp://feed.test/file"})
        return httpx.Response(200, text="secret")

    resolver = _resolver({"feed.test": [PUBLIC]})
    async with build_client(inner=httpx.MockTransport(handler), resolver=resolver) as c:
        with pytest.raises(BlockedDestinationError):
            await c.get("https://feed.test/feed")
    assert [request.url.host for request in calls] == ["feed.test"]
