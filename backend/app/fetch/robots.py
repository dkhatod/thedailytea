"""Robots.txt enforcement for the safe fetch mode (RFC 9309).

The safe client checks the origin's robots.txt before every request (cached per
origin in the shared host fetch runtime for ROBOTS_TTL_S) and returns a typed 403
refusal when the path is disallowed. Robots that are unreachable, rate limited
or answer 5xx refuse the fetch conservatively; 4xx means no rules. The crawler
also honours Crawl-delay / Request-rate when a site states one.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx

from app.fetch.budget import DEFERRED_HEADER, DEFERRED_STATUS, DEFERRED_VALUE
from app.fetch.pacing import OriginPacer
from app.fetch.scope import is_provider_api

ROBOTS_AGENT = "thedailytea"
ROBOTS_TTL_S = 3600.0
ROBOTS_TIMEOUT_S = 5.0
ROBOTS_HEADER = "X-Tea-Fetch-Policy"
ROBOTS_DISALLOWED = "robots-disallowed"


class _DeferredRobots(Exception):
    pass


@dataclass(frozen=True)
class RobotsRules:
    """The rules for one origin as this app reads them."""

    rules: tuple[tuple[str, str], ...] = ()
    crawl_delay_s: float | None = None
    allow_all: bool = False
    deny_all: bool = False
    sitemaps: tuple[str, ...] = ()

    def allows(self, path: str) -> bool:
        if self.allow_all:
            return True
        if self.deny_all:
            return False
        best_len = -1
        verdict = True
        for directive, pattern in self.rules:
            if not pattern:
                if directive == "disallow":
                    continue
                matched = True
            else:
                matched = _matches(pattern, path)
                if not matched:
                    continue
            length = len(pattern)
            if length > best_len or (length == best_len and directive == "allow"):
                best_len = length
                verdict = directive == "allow"
        return verdict


def _matches(pattern: str, path: str) -> bool:
    import re

    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = "".join(".*" if char == "*" else re.escape(char) for char in body)
    return re.match(regex + ("$" if anchored else ""), path) is not None


def _parse(text: str) -> RobotsRules:
    agents: dict[str, list[tuple[str, str]]] = {}
    delays: dict[str, float] = {}
    sitemaps: list[str] = []
    current: list[str] = []
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, _, value = line.partition(":")
        field = field.strip().casefold()
        value = value.strip()
        if field == "user-agent":
            if not last_was_agent:
                current = []
            current.append(value.casefold())
            last_was_agent = True
            continue
        if field == "sitemap":
            if value:
                sitemaps.append(value)
            last_was_agent = False
            continue
        if field not in ("allow", "disallow", "crawl-delay", "request-rate"):
            continue
        last_was_agent = False
        for agent in current:
            if field in ("allow", "disallow"):
                agents.setdefault(agent, []).append((field, value))
            elif field == "crawl-delay":
                try:
                    delay = float(value)
                except ValueError:
                    continue
                if delay > 0:
                    delays[agent] = max(delays.get(agent, 0.0), delay)
            elif field == "request-rate":
                parts = value.split("/")
                if len(parts) == 2:
                    try:
                        requests, seconds = int(parts[0]), int(parts[1])
                    except ValueError:
                        continue
                    if requests > 0 and seconds > 0:
                        delays[agent] = max(delays.get(agent, 0.0), seconds / requests)
    chosen = ROBOTS_AGENT if ROBOTS_AGENT in agents else "*"
    return RobotsRules(
        rules=tuple(agents.get(chosen, ())),
        crawl_delay_s=delays.get(chosen, delays.get("*")),
        sitemaps=tuple(sitemaps),
    )


def _rules_from_response(response: httpx.Response) -> RobotsRules:
    status = response.status_code
    if status == DEFERRED_STATUS and response.headers.get(DEFERRED_HEADER) == DEFERRED_VALUE:
        raise _DeferredRobots
    if status == 200:
        if response.headers.get("content-type", "").startswith("text/html"):
            return RobotsRules(deny_all=True)
        return _parse(response.text.lstrip("\ufeff"))
    if 400 <= status < 500 and status != 429:
        return RobotsRules(allow_all=True)
    return RobotsRules(deny_all=True)


class RobotsCache:
    """Per-origin robots cache with one in-flight fetch per origin."""

    def __init__(
        self,
        ttl_s: float = ROBOTS_TTL_S,
        *,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl_s = ttl_s
        self._monotonic = monotonic
        self._entries: dict[str, tuple[float, RobotsRules]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def peek(self, origin: str) -> RobotsRules | None:
        now = self._monotonic()
        entry = self._entries.get(origin)
        if entry is None or entry[0] <= now:
            return None
        return entry[1]

    async def rules(
        self,
        origin: str,
        *,
        fetch: Callable[[], Awaitable[httpx.Response]],
    ) -> RobotsRules:
        cached = self.peek(origin)
        if cached is not None:
            return cached
        lock = self._locks.setdefault(origin, asyncio.Lock())
        async with lock:
            now = self._monotonic()
            entry = self._entries.get(origin)
            if entry is not None and entry[0] > now:
                return entry[1]
            try:
                rules = await self._load(origin, fetch)
            except _DeferredRobots:
                return RobotsRules()
            self._entries[origin] = (now + self._ttl_s, rules)
            return rules

    async def _load(
        self, origin: str, fetch: Callable[[], Awaitable[httpx.Response]]
    ) -> RobotsRules:
        from app.fetch.guard import BlockedDestinationError, ResponseTooLargeError

        try:
            response = await asyncio.wait_for(fetch(), timeout=ROBOTS_TIMEOUT_S)
        except (BlockedDestinationError, ResponseTooLargeError, httpx.ConnectError):
            raise
        except (httpx.HTTPError, TimeoutError, OSError):
            return RobotsRules(deny_all=True)
        try:
            return _rules_from_response(response)
        finally:
            await response.aclose()


class RobotsGuardTransport(httpx.AsyncBaseTransport):
    """Checks robots.txt before each safe request and enforces crawl pacing."""

    def __init__(
        self,
        inner: httpx.AsyncBaseTransport,
        *,
        cache: RobotsCache | None = None,
        pacer: OriginPacer | None = None,
        sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._inner = inner
        self._cache = cache or RobotsCache()
        self._pacer = pacer or OriginPacer(sleep=sleep, monotonic=monotonic)

    async def rules(self, origin: str) -> RobotsRules:
        check_deferred = getattr(self._inner, "is_deferred", None)
        if callable(check_deferred) and check_deferred(f"{origin}/robots.txt"):
            return RobotsRules()
        request = httpx.Request("GET", f"{origin}/robots.txt")
        return await self._cache.rules(origin, fetch=lambda: self._fetch_robots(origin, request))

    def _deferred(self, request: httpx.Request) -> httpx.Response | None:
        check_deferred = getattr(self._inner, "deferred_response", None)
        if callable(check_deferred):
            return check_deferred(request)
        return None

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if request.method == "GET" and parts.path == "/robots.txt":
            return await self._inner.handle_async_request(request)
        if is_provider_api(url):
            return await self._inner.handle_async_request(request)
        rules = self._cache.peek(origin)
        if rules is None:
            deferred = self._deferred(request)
            if deferred is not None:
                return deferred
            rules = await self._cache.rules(
                origin, fetch=lambda: self._fetch_robots(origin, request)
            )
        path = parts.path or "/"
        if parts.query:
            path = f"{path}?{parts.query}"
        if not rules.allows(path):
            return httpx.Response(
                403,
                headers={ROBOTS_HEADER: ROBOTS_DISALLOWED},
                content=b"",
                request=request,
            )
        deferred = self._deferred(request)
        if deferred is not None:
            return deferred
        delay = rules.crawl_delay_s or 0.0
        if delay > 0:
            await self._pacer.wait(origin, delay)
        return await self._inner.handle_async_request(request)

    async def _fetch_robots(self, origin: str, request: httpx.Request) -> httpx.Response:
        from app.fetch.guard import USER_AGENT

        url = f"{origin}/robots.txt"
        for _ in range(5):
            robots_request = httpx.Request(
                "GET",
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "text/plain"},
                extensions=request.extensions,
            )
            response = await self._inner.handle_async_request(robots_request)
            location = response.headers.get("location")
            if response.status_code in (301, 302, 303, 307, 308) and location:
                await response.aclose()
                url = urljoin(url, location)
                continue
            return response
        raise httpx.TooManyRedirects("robots.txt redirects", request=request)

    async def aclose(self) -> None:
        await self._inner.aclose()


async def robots_rules(http: httpx.AsyncClient, origin: str) -> RobotsRules:
    guard = getattr(http, "_tea_robots", None)
    if guard is not None:
        return await guard.rules(origin)
    response = await http.get(f"{origin}/robots.txt", follow_redirects=True)
    try:
        try:
            return _rules_from_response(response)
        except _DeferredRobots:
            return RobotsRules()
    finally:
        await response.aclose()
