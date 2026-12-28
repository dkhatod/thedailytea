"""Stealth render — the walled-source door of the shared fetch layer (ADR-0036).

The worker imports this module. An explicit recipe preview may import it too,
but the Scrapling import stays lazy. It is the only module that imports
Scrapling; plugins reach the capability through `ctx.render` (SDK 1.1.0),
so the plugin boundary's "network only via `ctx`" invariant stays intact.

Cost model: one call is one browser launch, plus a Cloudflare interstitial
solve on the stealth default path (`solve_cloudflare=True`). A safe-opt-out
account never reaches this door; callers may pass `solve_cloudflare=False` to
disable solving explicitly. With resource loading disabled (see
`_scrapling_solver`) a cold render of the walled target takes ~20s in the
container; the 180s plugin budget leaves wide margin. There is no retry loop
and no cookie persistence: a walled page is a typed `unreachable` failure on
that one source (docs/plugins.md §6).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from app.fetch import BlockedDestinationError, Resolver, check_destination, system_resolver
from app.fetch.stealth import ScraplingBackend, StealthBackend, StealthUnavailable
from app.plugins.sdk import FailureKind, RenderedPage

logger = logging.getLogger("app.fetch.render")

DEFAULT_TIMEOUT_MS = 120_000
MAX_HTML_CHARS = 10 * 1024 * 1024

Check = Callable[[str], Awaitable[None]]
Solver = Callable[..., Awaitable[tuple[str, str, int]]]


class RenderError(Exception):
    """A render that produced no page. `kind` is a docs/plugins.md §6 kind."""

    def __init__(self, kind: FailureKind, detail: str) -> None:
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


async def _check_public(url: str, resolver: Resolver) -> None:
    try:
        await check_destination(url, resolver)
    except BlockedDestinationError as exc:
        raise RenderError("unreachable", str(exc)) from exc
    except httpx.ConnectError as exc:
        raise RenderError("unreachable", str(exc)) from exc


def _page_setup(check: Check) -> Callable[[Any], Awaitable[None]]:
    async def setup(page: Any) -> None:
        async def handler(route: Any) -> None:
            try:
                await check(route.request.url)
            except Exception:
                await route.abort()
                return
            await route.fallback()

        await page.route("**/*", handler)

    return setup


class RenderService:
    """One per process. Every render is one stealth fetch."""

    def __init__(
        self,
        *,
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
        solver: Solver | None = None,
        backend: StealthBackend | None = None,
        resolver: Resolver = system_resolver,
    ) -> None:
        self._timeout_ms = timeout_ms
        self._solver = solver
        self._backend = backend if backend is not None else ScraplingBackend()
        self._resolver = resolver

    @property
    def available(self) -> bool:
        return bool(self._backend.available)

    async def _check(self, url: str) -> None:
        await _check_public(url, self._resolver)

    async def render(self, url: str, *, solve_cloudflare: bool = True) -> RenderedPage:
        await self._check(url)
        solver = self._solver or self._backend.render
        try:
            inner_ms = max(self._timeout_ms - 10_000, 1_000)
            html, final_url, status = await asyncio.wait_for(
                solver(url, inner_ms, self._check, solve_cloudflare=solve_cloudflare),
                timeout=self._timeout_ms / 1000,
            )
        except TimeoutError:
            raise RenderError("timeout", "render timed out") from None
        except StealthUnavailable as exc:
            raise RenderError("unreachable", str(exc)) from None
        except RenderError:
            raise
        except Exception as exc:
            raise RenderError("unreachable", type(exc).__name__) from exc
        await self._check(final_url)
        if len(html) > MAX_HTML_CHARS:
            raise RenderError("unreachable", "page over size cap")
        return RenderedPage(html=html, final_url=final_url, status=status)
