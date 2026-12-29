"""Per-host request budget: pacing, a concurrency cap, and header-driven deferral.

The fetch layer owns politeness (ADR-0091 amendment 03, docs/plugins.md §5). One
`HostBudget` lives in the host fetch runtime and serves every host-owned client:

- **A token bucket per host** paces requests (burst `HOST_BURST`, then
  `HOST_RATE_PER_S` requests a second).
- **A concurrency cap per host** bounds requests in flight (`HOST_CONCURRENCY`).
- **Deferral, never an exception.** A response stating `Retry-After` (seconds or an
  HTTP-date) defers its host until then; a `Cache-Control: max-age` defers that
  address. A request inside a deferral window does not reach the network: the
  transport answers 429 with `Retry-After` and `X-Tea-Host-Budget: deferred`. That
  is the return flag the plugin reads to queue the work; nothing is dropped.

Pacing waits for a token (it is our own politeness); a deferral is returned at once
(the host told us when to come back). No new dependency: the map is thirty lines.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import httpx

#: Requests in flight to one host at once. 16 so the header-read cap (MAX_CONCURRENT = 8) is
#: never throttled when pictures share one host (measured: guardian's 46 header reads sat behind
#: the 4-slot host cap), and one YouTube source's 15 Shorts HEADs fit in one wave (live
#: 2026-12-17: 15 HEADs 2.65-3.19 s at 8 in flight, 1.61 s at 16). The burst stays 8.
HOST_CONCURRENCY = 16
#: Token bucket: burst then refill rate (requests a second) per host.
HOST_BURST = 8
HOST_RATE_PER_S = 32.0

#: The synthetic answer a deferred request gets, and the header that names it.
DEFERRED_STATUS = 429
DEFERRED_HEADER = "X-Tea-Host-Budget"
DEFERRED_VALUE = "deferred"


@dataclass(frozen=True)
class Deferred:
    """A request the budget does not send now: come back at `next_check_at`."""

    host: str
    next_check_at: datetime
    wait_s: float


def _lower(headers: Mapping[str, str]) -> dict[str, str]:
    return {str(k).lower(): str(v) for k, v in headers.items()}


def retry_after_delay(headers: Mapping[str, str], now: datetime) -> timedelta | None:
    """`Retry-After` as a delay from `now`: integer seconds or an HTTP-date."""
    value = _lower(headers).get("retry-after", "").strip()
    if not value:
        return None
    if value.isdigit():
        seconds = float(value)
    else:
        try:
            when = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        seconds = (when - now).total_seconds()
    return timedelta(seconds=seconds) if seconds > 0 else None


def max_age_delay(headers: Mapping[str, str]) -> timedelta | None:
    """`Cache-Control: max-age=N` as a delay; `no-store`/`0` states none."""
    control = _lower(headers).get("cache-control", "")
    best: timedelta | None = None
    for part in control.split(","):
        name, _, value = part.strip().partition("=")
        if name.strip().lower() != "max-age":
            continue
        text = value.strip().strip('"')
        if not text.isdigit():
            continue
        age = timedelta(seconds=int(text))
        if age.total_seconds() > 0 and (best is None or age > best):
            best = age
    return best


def next_check_after(headers: Mapping[str, str], now: datetime) -> timedelta | None:
    """The longer of the response's own next-check signals, or `None`."""
    delays = [d for d in (retry_after_delay(headers, now), max_age_delay(headers)) if d is not None]
    return max(delays) if delays else None


class HostBudget:
    """One run's per-host pacing, concurrency and deferral windows."""

    def __init__(
        self,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        concurrency: int = HOST_CONCURRENCY,
        rate: float = HOST_RATE_PER_S,
        burst: int = HOST_BURST,
        sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
    ) -> None:
        self._now = now
        self._concurrency = max(1, concurrency)
        self._rate = rate
        self._burst = float(max(1, burst))
        self._sleep = sleep
        self._slots: dict[str, asyncio.Semaphore] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._tokens: dict[str, float] = {}
        self._refilled: dict[str, float] = {}
        self._next_at: dict[str, datetime] = {}
        self._fresh_until: dict[str, datetime] = {}
        self.deferred = 0

    def deferred_for(self, url: str) -> Deferred | None:
        """The deferral covering `url` now, or `None` when it may be sent."""
        host = urlsplit(url).netloc
        now = self._now()
        until = self._next_at.get(host)
        if until is not None:
            if until > now:
                return Deferred(host, until, (until - now).total_seconds())
            self._next_at.pop(host, None)
        fresh = self._fresh_until.get(url)
        if fresh is not None:
            if fresh > now:
                return Deferred(host, fresh, (fresh - now).total_seconds())
            self._fresh_until.pop(url, None)
        return None

    @asynccontextmanager
    async def slot(self, url: str) -> AsyncIterator[None]:
        """Hold a concurrency slot and a token for the host while the request runs."""
        host = urlsplit(url).netloc
        gate = self._slots.setdefault(host, asyncio.Semaphore(self._concurrency))
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with gate:
            await self._take_token(host, lock)
            yield

    async def _take_token(self, host: str, lock: asyncio.Lock) -> None:
        while True:
            async with lock:
                now = time.monotonic()
                tokens = min(
                    self._burst,
                    self._tokens.get(host, self._burst)
                    + (now - self._refilled.get(host, now)) * self._rate,
                )
                self._refilled[host] = now
                if tokens >= 1.0:
                    self._tokens[host] = tokens - 1.0
                    return
                self._tokens[host] = tokens
                wait = (1.0 - tokens) / self._rate if self._rate > 0 else 0.05
            await self._sleep(max(wait, 0.005))

    def note_response(self, url: str, status: int, headers: Mapping[str, str]) -> datetime | None:
        """Record the next check a response states; returns it when it states one."""
        now = self._now()
        host = urlsplit(url).netloc
        until: datetime | None = None
        retry = retry_after_delay(headers, now)
        if retry is not None:
            until = now + retry
            self._next_at[host] = max(self._next_at.get(host, until), until)
        age = max_age_delay(headers)
        if age is not None and status < 400:
            url_until = now + age
            self._fresh_until[url] = max(self._fresh_until.get(url, url_until), url_until)
            until = max(until or url_until, url_until)
        return until


class BudgetTransport(httpx.AsyncBaseTransport):
    """Applies a `HostBudget` around the guarded transport.

    Pacing waits inside `slot`; a deferred host gets the synthetic 429 at once, so a
    caller learns the next check without sleeping past its own budget.
    """

    def __init__(self, inner: httpx.AsyncBaseTransport, *, budget: HostBudget) -> None:
        self._inner = inner
        self._budget = budget

    def is_deferred(self, url: str) -> bool:
        return self._budget.deferred_for(url) is not None

    def deferred_response(self, request: httpx.Request) -> httpx.Response | None:
        deferred = self._budget.deferred_for(str(request.url))
        if deferred is None:
            return None
        self._budget.deferred += 1
        wait = max(1, math.ceil(deferred.wait_s))
        return httpx.Response(
            DEFERRED_STATUS,
            headers={"Retry-After": str(wait), DEFERRED_HEADER: DEFERRED_VALUE},
            content=b"",
            request=request,
        )

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        deferred = self.deferred_response(request)
        if deferred is not None:
            return deferred
        async with self._budget.slot(url):
            response = await self._inner.handle_async_request(request)
            self._budget.note_response(url, response.status_code, response.headers)
            return response

    async def aclose(self) -> None:
        await self._inner.aclose()
