"""Guarded HTTP transport: destination rules, pinned connections and body caps."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, cast

import httpcore
import httpx

from app.fetch.address import Resolver, is_public_address, system_resolver
from app.fetch.budget import BudgetTransport, HostBudget
from app.fetch.policy import SAFE, FetchMode
from app.fetch.robots import RobotsGuardTransport
from app.fetch.stealth import stealth_headers

USER_AGENT = "TheDailyTea/0.1 (+self-hosted feed reader)"
DEFAULT_TIMEOUT_S = 10.0
DEFAULT_MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5

SocketOption = (
    tuple[int, int, int] | tuple[int, int, bytes | bytearray] | tuple[int, int, None, int]
)


class BlockedDestinationError(httpx.TransportError):
    """The destination resolves to an address the fetch layer refuses to reach."""


class ResponseTooLargeError(httpx.TransportError):
    """The response body exceeded the size cap."""


class PinnedNetworkBackend(httpcore.AsyncNetworkBackend):
    """Validates the resolved addresses and opens the socket to one of those addresses."""

    def __init__(
        self, resolver: Resolver, inner: httpcore.AsyncNetworkBackend | None = None
    ) -> None:
        self._resolver = resolver
        backend = cast(httpcore.AsyncNetworkBackend, httpcore.AnyIOBackend())
        if inner is not None:
            backend = inner
        self._inner = backend

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,  # noqa: ASYNC109
        local_address: str | None = None,
        socket_options: Iterable[SocketOption] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        try:
            addresses = await self._resolver(host, port)
        except OSError as exc:
            raise httpcore.ConnectError(f"cannot resolve {host}") from exc
        if not addresses or not all(is_public_address(a) for a in addresses):
            raise BlockedDestinationError(f"destination not allowed: {host}")
        last: Exception | None = None
        for address in addresses:
            try:
                return await self._inner.connect_tcp(
                    host=address,
                    port=port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last = exc
        raise last or httpcore.ConnectError(f"cannot connect to {host}")

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,  # noqa: ASYNC109
        socket_options: Iterable[SocketOption] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        return await self._inner.connect_unix_socket(
            path, timeout=timeout, socket_options=socket_options
        )

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


def _pinned_transport(resolver: Resolver) -> httpx.AsyncHTTPTransport:
    transport = httpx.AsyncHTTPTransport()
    pool = cast(httpcore.AsyncConnectionPool, transport._pool)
    pool._network_backend = PinnedNetworkBackend(resolver)
    return transport


async def check_destination(url: str | httpx.URL, resolver: Resolver) -> None:
    parsed = url if isinstance(url, httpx.URL) else httpx.URL(url)
    if parsed.scheme not in ("http", "https"):
        raise BlockedDestinationError(f"scheme not allowed: {parsed.scheme}")
    host = parsed.host
    if not host:
        raise BlockedDestinationError("no host")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addresses = await resolver(host, port)
    except OSError as exc:
        raise httpx.ConnectError(f"cannot resolve {host}") from exc
    if not addresses or not all(is_public_address(a) for a in addresses):
        raise BlockedDestinationError(f"destination not allowed: {host}")


class GuardedTransport(httpx.AsyncBaseTransport):
    """Checks the destination, then delegates and caps the body size."""

    def __init__(
        self,
        inner: httpx.AsyncBaseTransport | None = None,
        *,
        resolver: Resolver = system_resolver,
        max_bytes: int = DEFAULT_MAX_BYTES,
    ) -> None:
        self._inner = inner if inner is not None else _pinned_transport(resolver)
        self._resolver = resolver
        self._max_bytes = max_bytes

    async def _check(self, request: httpx.Request) -> None:
        try:
            await check_destination(request.url, self._resolver)
        except httpx.ConnectError as exc:
            raise httpx.ConnectError(str(exc), request=request) from exc
        except BlockedDestinationError as exc:
            raise BlockedDestinationError(str(exc), request=request) from exc

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        await self._check(request)
        response = await self._inner.handle_async_request(request)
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
    budget: HostBudget | None = None,
    mode: FetchMode = SAFE,
) -> httpx.AsyncClient:
    """The guarded client for one fetch policy. Safe mode enforces robots.txt.

    `inner` and `resolver` exist for tests: pass an `httpx.MockTransport` and a
    fake resolver to exercise the guard without the network. The returned client
    remembers how to rebuild itself for another policy (a per-source stealth
    opt-out shares the same budget and mock transport).
    """
    shared_budget = budget if budget is not None else HostBudget()
    guarded = GuardedTransport(inner, resolver=resolver, max_bytes=max_bytes)
    transport: httpx.AsyncBaseTransport = BudgetTransport(guarded, budget=shared_budget)
    if mode == SAFE:
        transport = RobotsGuardTransport(transport)
        headers = {"User-Agent": USER_AGENT}
    else:
        headers = stealth_headers() or {"User-Agent": USER_AGENT}
    client = httpx.AsyncClient(
        transport=transport,
        timeout=httpx.Timeout(timeout_s),
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
        headers=headers,
    )
    cast(Any, client)._tea_rebuild = lambda next_mode: build_client(
        timeout_s=timeout_s,
        max_bytes=max_bytes,
        inner=inner,
        resolver=resolver,
        budget=shared_budget,
        mode=next_mode,
    )
    return client
