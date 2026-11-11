"""One open page, kept warm for the live recipe desk (ADR-0069).

Reading a page and asking it questions are different costs. A read is an
outbound request, and in render mode a browser launch; a question is a selector
pass over a document the worker already holds. The desk reads once and asks many
times, so the request that fetches a page leaves the document here under an
opaque token, and every later selector edit redeems it.

A tab is a cache, not state. It is bounded in time, in count and in bytes, it
belongs to one reader, and losing it is normal: a token that is gone makes the
caller re-read the page, never fail. Nothing here is shared between processes, so
a multi-worker deployment simply re-reads when a probe lands on the wrong worker.
"""

from __future__ import annotations

import secrets
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass

# Ten minutes is far longer than one editing session and short enough that a
# forgotten tab cannot hold a large document for the life of the worker.
TAB_TTL_S = 600.0
# The worker's whole budget. Two dozen real pages is a working set, not a corpus.
MAX_TABS = 24
MAX_TABS_PER_USER = 3
# A page bigger than this is not worth holding; the caller falls back to one-off
# previews instead of the warm desk.
MAX_TAB_BYTES = 6_000_000


@dataclass(frozen=True, slots=True)
class PageTab:
    """A fetched page, held for one reader."""

    token: str
    user_id: uuid.UUID
    url: str
    status: int
    html: str
    opened_at: float


class PageTabs:
    """Bounded, disposable store of open pages. One job: keep a document warm."""

    def __init__(
        self,
        *,
        ttl_s: float = TAB_TTL_S,
        max_tabs: int = MAX_TABS,
        max_tabs_per_user: int = MAX_TABS_PER_USER,
        max_bytes: int = MAX_TAB_BYTES,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl_s = ttl_s
        self._max_tabs = max_tabs
        self._max_tabs_per_user = max_tabs_per_user
        self._max_bytes = max_bytes
        self._clock = clock
        self._tabs: dict[str, PageTab] = {}

    def open(self, *, user_id: uuid.UUID, url: str, status: int, html: str) -> str | None:
        """Hold one page and return its token, or None when it is too big to keep."""
        if not html or len(html) > self._max_bytes:
            return None
        now = self._clock()
        self._expire(now)
        self._drop_reader_overflow(user_id)
        token = secrets.token_urlsafe(18)
        self._tabs[token] = PageTab(
            token=token,
            user_id=user_id,
            url=url,
            status=status,
            html=html,
            opened_at=now,
        )
        self._drop_global_overflow()
        return token

    def read(self, *, user_id: uuid.UUID, token: str) -> PageTab | None:
        """Return the reader's own tab, or None when it expired or never existed.

        A token from another reader is not an error the caller can tell apart from
        a stale one: both answer None, and both make the client re-read.
        """
        self._expire(self._clock())
        tab = self._tabs.get(token)
        if tab is None or tab.user_id != user_id:
            return None
        return tab

    def clear(self) -> None:
        """Drop every tab. Tests and shutdown only."""
        self._tabs.clear()

    def _expire(self, now: float) -> None:
        for token in [k for k, v in self._tabs.items() if now - v.opened_at > self._ttl_s]:
            del self._tabs[token]

    def _drop_reader_overflow(self, user_id: uuid.UUID) -> None:
        mine = sorted(
            (v for v in self._tabs.values() if v.user_id == user_id),
            key=lambda tab: tab.opened_at,
        )
        while len(mine) >= self._max_tabs_per_user:
            del self._tabs[mine.pop(0).token]

    def _drop_global_overflow(self) -> None:
        while len(self._tabs) > self._max_tabs:
            oldest = min(self._tabs.values(), key=lambda tab: tab.opened_at)
            del self._tabs[oldest.token]


TABS = PageTabs()
