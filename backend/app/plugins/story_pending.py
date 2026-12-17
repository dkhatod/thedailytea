"""Queued story fetches: the pending frontier and the feed's own retention window.

A story the run cannot fetch now is **owed**, not lost (ADR-0091 am. 03): it is queued in
`ctx.state["pending"]` with a next-check time, and a later run takes it, oldest-expiring
first. The queue is bounded by the source's own window: a feed lists a fixed depth of
items, so an entry stays offered for about the span its published moments cover. A deferral
past that window would lose the story, so it is fetched now (priority backfill) instead.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping, Sequence
from typing import Any

#: Used when a feed states fewer than two dated entries: one day is a conservative window.
DEFAULT_WINDOW_S = 24 * 60 * 60
MIN_WINDOW_S = 60 * 60
MAX_WINDOW_S = 30 * 24 * 60 * 60


def _when(value: object) -> dt.datetime | None:
    if isinstance(value, dt.datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=dt.UTC)
    if isinstance(value, str):
        try:
            parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=dt.UTC)
    return None


def retention_window(items: Sequence[Mapping[str, Any]]) -> dt.timedelta:
    """How long a feed keeps an entry offered, estimated from its own depth and cadence.

    The oldest and newest published moments state the span the feed's depth covers; one
    more gap is the margin before an entry falls off. Clamped to [1 h, 30 d].
    """
    moments = sorted(
        _when(item.get("published_at"))
        for item in items
        if _when(item.get("published_at")) is not None
    )
    dated = [moment for moment in moments if moment is not None]
    if len(dated) < 2:
        return dt.timedelta(seconds=DEFAULT_WINDOW_S)
    span = dated[-1] - dated[0]
    cadence = span / (len(dated) - 1)
    seconds = (span + cadence).total_seconds()
    return dt.timedelta(seconds=min(MAX_WINDOW_S, max(MIN_WINDOW_S, seconds)))


def new_entry(
    *,
    url: str,
    fingerprint: str,
    now: dt.datetime,
    window: dt.timedelta,
) -> dict[str, Any]:
    """A fresh pending entry: first seen now, due now, expiring with the feed's window."""
    stamp = now.isoformat()
    return {
        "url": url,
        "fingerprint": fingerprint,
        "first_seen": stamp,
        "next_check_at": stamp,
        "expires_at": (now + window).isoformat(),
        "attempts": 0,
    }


def next_check(entry: Mapping[str, Any], fallback: dt.datetime) -> dt.datetime:
    return _when(entry.get("next_check_at")) or fallback


def expires(entry: Mapping[str, Any], fallback: dt.datetime) -> dt.datetime:
    return _when(entry.get("expires_at")) or (fallback + dt.timedelta(seconds=DEFAULT_WINDOW_S))


def clamp_deferral(
    candidate: dt.datetime, entry: Mapping[str, Any], now: dt.datetime
) -> dt.datetime:
    """A next check past the entry's retention window is fetched now, not waited for."""
    return now if candidate >= expires(entry, now) else candidate
