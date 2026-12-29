"""Build guarded HTTP clients for a fetch policy and transport scope."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, cast

import httpx

from app.fetch.address import Resolver, system_resolver
from app.fetch.budget import BudgetTransport, HostBudget
from app.fetch.guard import (
    DEFAULT_MAX_BYTES,
    DEFAULT_TIMEOUT_S,
    MAX_REDIRECTS,
    USER_AGENT,
    GuardedTransport,
)
from app.fetch.policy import SAFE, FetchMode
from app.fetch.robots import RobotsGuardTransport
from app.fetch.runtime import FetchRuntime, host_runtime
from app.fetch.scope import CONTENT, PROVIDER_API, TransportScope
from app.fetch.stealth import stealth_headers


def build_client(
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    max_bytes: int = DEFAULT_MAX_BYTES,
    inner: httpx.AsyncBaseTransport | None = None,
    resolver: Resolver = system_resolver,
    budget: HostBudget | None = None,
    runtime: FetchRuntime | None = None,
    mode: FetchMode = SAFE,
    scope: TransportScope = CONTENT,
) -> httpx.AsyncClient:
    """The guarded client for one fetch policy and transport scope.

    By default the client uses the host fetch runtime shared by every host-owned
    client on the running event loop (one loop per API or worker process):
    per-origin robots cache, host budget and pacing/deferral. A caller may pass
    its own `runtime`, or a `budget` for an isolated runtime. `inner` and
    `resolver` exist for tests: pass an `httpx.MockTransport` and a fake
    resolver to exercise the guard without the network. The returned client
    remembers how to rebuild itself for another policy (a per-source stealth
    switch shares the same runtime and mock transport).
    """
    if runtime is None:
        runtime = FetchRuntime(budget=budget) if budget is not None else host_runtime()
    elif budget is not None and budget is not runtime.budget:
        runtime = FetchRuntime(budget=budget, robots=runtime.robots, pacer=runtime.pacer)
    guarded = GuardedTransport(inner, resolver=resolver, max_bytes=max_bytes)
    transport: httpx.AsyncBaseTransport = BudgetTransport(guarded, budget=runtime.budget)
    robots_transport: RobotsGuardTransport | None = None
    if mode == SAFE:
        robots_transport = RobotsGuardTransport(
            transport, cache=runtime.robots, pacer=runtime.pacer
        )
        transport = robots_transport
    headers = (
        {"User-Agent": USER_AGENT}
        if mode == SAFE
        else stealth_headers() or {"User-Agent": USER_AGENT}
    )
    client = httpx.AsyncClient(
        transport=transport,
        timeout=httpx.Timeout(timeout_s),
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
        headers=headers,
    )
    cast(Any, client)._tea_scope = scope
    cast(Any, client)._tea_mode = mode
    cast(Any, client)._tea_robots = robots_transport

    def rebuild(next_mode: FetchMode, next_scope: TransportScope = scope) -> httpx.AsyncClient:
        return build_client(
            timeout_s=timeout_s,
            max_bytes=max_bytes,
            inner=inner,
            resolver=resolver,
            runtime=runtime,
            mode=next_mode,
            scope=next_scope,
        )

    cast(Any, client)._tea_rebuild = rebuild
    return client


def rebuild_client(
    http: httpx.AsyncClient, *, mode: FetchMode, scope: TransportScope
) -> tuple[httpx.AsyncClient, bool]:
    """A client for another policy/scope, or the same client when it cannot rebuild."""
    if getattr(http, "_tea_scope", None) == scope and getattr(http, "_tea_mode", None) == mode:
        return http, False
    rebuild = getattr(http, "_tea_rebuild", None)
    if rebuild is None:
        return http, False
    return rebuild(mode, scope), True


@asynccontextmanager
async def provider_api_http(http: httpx.AsyncClient) -> AsyncIterator[httpx.AsyncClient]:
    """Provider API/OAuth calls use the robots-exempt scope for one call."""
    api, owns = rebuild_client(http, mode=SAFE, scope=PROVIDER_API)
    try:
        yield api
    finally:
        if owns:
            await api.aclose()
