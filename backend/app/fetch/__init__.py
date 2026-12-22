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
- **A per-host budget** (`app.fetch.budget`, ADR-0091 am. 03): a token bucket and a
  concurrency cap per host, and a deferral window from `Retry-After` (seconds or
  HTTP-date) or `Cache-Control: max-age`. A deferred request answers 429 with
  `Retry-After` and `X-Tea-Host-Budget: deferred` — a return flag, never an exception
  and never a drop.

Known MVP gap: the check resolves the name, then the connection resolves it
again (a DNS-rebinding window). Pinning the checked address needs a custom
connection pool; recorded in docs/adr/0009.

Not yet here (docs/plugins.md §5): retry with backoff and the shared response
cache. Conditional GETs are a plugin's own `ctx.state` (ETag, If-Modified-Since).

This module imports nothing from the domain layers (import-linter contract
"The fetch layer does not depend on domain layers").
"""

from __future__ import annotations

import httpx2 as httpx

from app.fetch.address import Resolver, is_public_address, system_resolver
from app.fetch.budget import BudgetTransport, HostBudget

__all__ = [
    "BlockedDestinationError",
    "ResponseTooLargeError",
    "build_client",
    "is_public_address",
    "system_resolver",
]

USER_AGENT = "TheDailyTea/0.1 (+self-hosted feed reader)"
DEFAULT_TIMEOUT_S = 10.0
DEFAULT_MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5


class BlockedDestinationError(httpx.TransportError):
    """The destination resolves to an address the fetch layer refuses to reach."""


class ResponseTooLargeError(httpx.TransportError):
    """The response body exceeded the size cap."""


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
    guarded = GuardedTransport(inner, resolver=resolver, max_bytes=max_bytes)
    return httpx.AsyncClient(
        transport=BudgetTransport(guarded, budget=HostBudget()),
        timeout=httpx.Timeout(timeout_s),
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
        headers={"User-Agent": USER_AGENT},
    )
