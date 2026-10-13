"""The shared fetch layer: the only route to the network (docs/plugins.md §5).

Plugins receive the client built here as `ctx.http`. It enforces:

- **Timeouts** on connect, read, write and pool acquisition.
- **A response size cap** on the decoded body, applied while it streams, so a
  huge, endless or gzip-bombed response cannot exhaust memory.
- **SSRF blocking.** Before every request — including every redirect hop,
  because httpx sends each hop through the transport — the host is resolved
  and every address must be public. Private, loopback, link-local, multicast,
  reserved and unspecified ranges are rejected.
- **A redirect limit.**

Known MVP gap: the check resolves the name, then the connection resolves it
again (a DNS-rebinding window). Pinning the checked address needs a custom
connection pool; recorded in docs/adr/0009.

Not yet here (docs/plugins.md §5): per-host rate limits, retry with backoff,
and the shared response cache. Conditional GETs need the SDK to let a plugin
write `ctx.state`, which is a separate SDK change.

This module imports nothing from the domain layers (import-linter contract
"The fetch layer does not depend on domain layers").
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable

import httpx

USER_AGENT = "TheDailyTea/0.1 (+self-hosted feed reader)"
DEFAULT_TIMEOUT_S = 10.0
DEFAULT_MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5

Resolver = Callable[[str, int], Awaitable[list[str]]]


class BlockedDestinationError(httpx.TransportError):
    """The destination resolves to an address the fetch layer refuses to reach."""


class ResponseTooLargeError(httpx.TransportError):
    """The response body exceeded the size cap."""


async def system_resolver(host: str, port: int) -> list[str]:
    """Every address `host` resolves to, through the OS resolver."""
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [str(info[4][0]) for info in infos]


def is_public_address(address: str) -> bool:
    """True only for globally routable unicast addresses."""
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


class GuardedTransport(httpx.AsyncBaseTransport):
    """Checks the destination, then delegates and caps the body size."""

    def __init__(
        self,
        inner: httpx.AsyncBaseTransport | None = None,
        *,
        resolver: Resolver = system_resolver,
        max_bytes: int = DEFAULT_MAX_BYTES,
    ) -> None:
        self._inner = inner or httpx.AsyncHTTPTransport()
        self._resolver = resolver
        self._max_bytes = max_bytes

    async def _check(self, request: httpx.Request) -> None:
        url = request.url
        if url.scheme not in ("http", "https"):
            raise BlockedDestinationError(f"scheme not allowed: {url.scheme}", request=request)
        host = url.host
        if not host:
            raise BlockedDestinationError("no host", request=request)
        port = url.port or (443 if url.scheme == "https" else 80)
        try:
            addresses = await self._resolver(host, port)
        except OSError as exc:
            raise httpx.ConnectError(f"cannot resolve {host}", request=request) from exc
        if not addresses or not all(is_public_address(a) for a in addresses):
            raise BlockedDestinationError(f"destination not allowed: {host}", request=request)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        await self._check(request)
        response = await self._inner.handle_async_request(request)
        # Count *decoded* bytes, so a small gzip bomb cannot slip under the cap.
        # The body is handed on decoded, so the encoding headers go with it.
        body = bytearray()
        try:
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > self._max_bytes:
                    raise ResponseTooLargeError(
                        f"response over {self._max_bytes} bytes", request=request
                    )
        finally:
            await response.aclose()
        headers = httpx.Headers(response.headers)
        for name in ("content-encoding", "content-length", "transfer-encoding"):
            headers.pop(name, None)
        return httpx.Response(
            status_code=response.status_code,
            headers=headers,
            content=bytes(body),
            request=request,
            extensions=response.extensions,
        )

    async def aclose(self) -> None:
        await self._inner.aclose()


def build_client(
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    max_bytes: int = DEFAULT_MAX_BYTES,
    inner: httpx.AsyncBaseTransport | None = None,
    resolver: Resolver = system_resolver,
) -> httpx.AsyncClient:
    """The client handed to plugins as `ctx.http`. One per worker process.

    `inner` and `resolver` exist for tests: pass an `httpx.MockTransport` and a
    fake resolver to exercise the guard without the network.
    """
    return httpx.AsyncClient(
        transport=GuardedTransport(inner, resolver=resolver, max_bytes=max_bytes),
        timeout=httpx.Timeout(timeout_s),
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
        headers={"User-Agent": USER_AGENT},
    )
