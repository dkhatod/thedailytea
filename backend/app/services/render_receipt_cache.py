"""A bounded per-process cache of verified render receipts."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

from app.curated.contracts.composition_identity import ReplayReceipt

MAX_RENDER_RECEIPT_CACHE_ENTRIES = 16
RENDER_RECEIPT_CACHE_TTL_SECONDS = 60.0

CacheKey = tuple[str, str, str]


@dataclass(frozen=True)
class RenderReceiptCacheEntry:
    content_digest: str
    assets_digest: str
    receipt: ReplayReceipt
    stored_at: float


class RenderReceiptCache:
    def __init__(
        self,
        *,
        max_entries: int = MAX_RENDER_RECEIPT_CACHE_ENTRIES,
        ttl_seconds: float = RENDER_RECEIPT_CACHE_TTL_SECONDS,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._max_entries = max_entries
        self._ttl_seconds = ttl_seconds
        self._clock = clock or time.monotonic
        self._entries: OrderedDict[CacheKey, RenderReceiptCacheEntry] = OrderedDict()
        self._lock = Lock()

    def lookup(self, key: CacheKey) -> RenderReceiptCacheEntry | None:
        now = self._clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            if now - entry.stored_at >= self._ttl_seconds:
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            return entry

    def store(
        self,
        key: CacheKey,
        *,
        content_digest: str,
        assets_digest: str,
        receipt: ReplayReceipt,
    ) -> None:
        entry = RenderReceiptCacheEntry(
            content_digest=content_digest,
            assets_digest=assets_digest,
            receipt=receipt,
            stored_at=self._clock(),
        )
        with self._lock:
            self._entries[key] = entry
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)

    def discard(self, key: CacheKey) -> None:
        with self._lock:
            self._entries.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)


render_receipt_cache = RenderReceiptCache()
