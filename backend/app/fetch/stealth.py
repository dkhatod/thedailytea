"""Optional stealth backend: Scrapling behind the host capability seam.

Safe mode never imports this stack. Stealth mode is only selected after the
account records an explicit opt-out acknowledgement, and a missing optional
dependency is a typed refusal rather than an import-time failure or a fake
result. No secrets are passed to the backend or logged.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from importlib import util as importlib_util
from typing import Any, Protocol

Check = Callable[[str], Awaitable[None]]

REQUIRED_MODULES = (
    "scrapling",
    "click",
    "curl_cffi",
    "playwright",
    "playwright_blocker",
    "patchright",
    "browserforge",
    "apify_fingerprint_datapoints",
    "anyio",
    "protego",
)

INSTALL_HINT = (
    "fix: `uv sync --extra stealth` + `python -m playwright install chromium` "
    "(Docker: `INSTALL_STEALTH=1`)"
)


class StealthUnavailable(Exception):
    """The optional stealth backend is not installed or usable."""


class StealthBackend(Protocol):
    name: str
    available: bool

    async def render(
        self, url: str, timeout_ms: int, check: Check, solve_cloudflare: bool = False
    ) -> tuple[str, str, int]: ...


def _missing_modules() -> tuple[str, ...]:
    missing: list[str] = []
    for name in REQUIRED_MODULES:
        try:
            if importlib_util.find_spec(name) is None:
                missing.append(name)
        except (ImportError, ValueError):
            missing.append(name)
    return tuple(missing)


def _unavailable(missing: tuple[str, ...] | str | None = None) -> str:
    if isinstance(missing, str):
        return f"stealth engine unavailable: missing {missing}; {INSTALL_HINT}"
    if missing:
        shown = ", ".join(missing[:3])
        extra = f" (+{len(missing) - 3} more)" if len(missing) > 3 else ""
        return f"stealth engine unavailable: missing {shown}{extra}; {INSTALL_HINT}"
    return f"stealth engine unavailable: scrapling[fetchers]; {INSTALL_HINT}"


def _browser_unavailable() -> str:
    return (
        "stealth browser unavailable: run `python -m playwright install chromium` "
        "(Docker: rebuild with `INSTALL_STEALTH=1`)"
    )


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
        return not _missing_modules()

    async def render(
        self, url: str, timeout_ms: int, check: Check, solve_cloudflare: bool = False
    ) -> tuple[str, str, int]:
        missing = _missing_modules()
        if missing:
            raise StealthUnavailable(_unavailable(missing))
        try:
            from scrapling.fetchers import StealthyFetcher
        except ImportError as exc:
            raise StealthUnavailable(_unavailable(exc.name)) from exc
        try:
            page = await StealthyFetcher.async_fetch(
                url,
                headless=True,
                disable_resources=True,
                block_ads=True,
                hide_canvas=True,
                block_webrtc=True,
                solve_cloudflare=solve_cloudflare,
                retries=1,
                timeout=timeout_ms,
                page_setup=_page_setup(check),
            )
        except ImportError as exc:
            raise StealthUnavailable(_unavailable(exc.name)) from exc
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                raise StealthUnavailable(_browser_unavailable()) from exc
            raise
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
