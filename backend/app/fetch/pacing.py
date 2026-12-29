"""Per-origin crawl pacing shared by concurrent requests in one fetch runtime."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable


class OriginPacer:
    """Reserves one ordered slot per origin under a lock, then sleeps until it."""

    def __init__(
        self,
        *,
        sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._sleep = sleep
        self._monotonic = monotonic
        self._next_at: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def wait(self, origin: str, delay: float) -> None:
        lock = self._locks.setdefault(origin, asyncio.Lock())
        async with lock:
            now = self._monotonic()
            wait = self._next_at.get(origin, now) - now
            if wait > 0:
                await self._sleep(wait)
            self._next_at[origin] = self._monotonic() + delay
