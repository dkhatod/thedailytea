"""Optional stealth backend: Scrapling behind the host capability seam.

Safe mode never imports this stack. Stealth mode is only selected after the
account records an explicit opt-out acknowledgement, and a missing optional
dependency is a typed refusal rather than an import-time failure or a fake
result. No secrets are passed to the backend or logged.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

Check = Callable[[str], Awaitable[None]]


class StealthUnavailable(Exception):
    """The optional stealth backend is not installed or usable."""


class StealthBackend(Protocol):
    name: str
    available: bool

    async def render(self, url: str, timeout_ms: int, check: Check) -> tuple[str, str, int]: ...


def _page_setup(check: Check) -> Callable[[object], Awaitable[None]]:
    async def setup(page: object) -> None:
        any_page: Any = page

        async def handler(route_obj: object) -> None:
            any_route: Any = route_obj
            url = str(any_route.request.url)
            try:
                await check(url)
            except Exception:
                await any_route.abort()
                return
            await any_route.fallback()

        await any_page.route("**/*", handler)

    return setup


class ScraplingBackend:
    """Scrapling's browser renderer, imported only when a render runs."""

    name = "scrapling"

    @property
    def available(self) -> bool:
        from importlib.util import find_spec

        try:
            return find_spec("scrapling") is not None and find_spec("patchright") is not None
        except (ImportError, ValueError):
            return False

    async def render(self, url: str, timeout_ms: int, check: Check) -> tuple[str, str, int]:
        try:
            from scrapling.fetchers import StealthyFetcher
        except ImportError as exc:
            raise StealthUnavailable("stealth engine unavailable: scrapling[fetchers]") from exc
        try:
            page = await StealthyFetcher.async_fetch(
                url,
                headless=True,
                disable_resources=True,
                block_ads=True,
                hide_canvas=True,
                block_webrtc=True,
                solve_cloudflare=False,
                retries=1,
                timeout=timeout_ms,
                page_setup=_page_setup(check),
            )
        except ImportError as exc:
            raise StealthUnavailable("stealth engine unavailable: scrapling[fetchers]") from exc
        return page.html_content or "", str(page.url), int(page.status)


def stealth_headers() -> dict[str, str]:
    """Browser-like headers for an opted-in stealth HTTP client.

    Uses Scrapling's optional header generator when installed; otherwise falls
    back to no deceptive header override (the fetch layer's default UA).
    """
    try:
        from scrapling.engines.toolbelt.fingerprints import generate_headers

        generated = generate_headers(browser_mode=True)
        return {str(k): str(v) for k, v in generated.items()}
    except Exception:
        return {}
