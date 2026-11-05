"""The item time axis (docs/composition.md §2 step 2; ADR-0037).

Not every item ages like an article. An `event` has no publish time; its
meaningful time is the moment it *happens*. Reading it through the article
clock (`published_at or first_seen_at`) made an upcoming event look new once,
in the edition composed right after its first fetch, and stale after that.

So the clock is **type-declared**: a type names the payload key that carries
its time (`EVENT_TIME_KEYS`), and this module is the one place that turns that
into a `datetime` for the pool, the window and the rankers.

Three rules live here, so no other layer restates them:

- **Parse.** Only a timezone-aware ISO 8601 string counts. A drifted payload is
  `None`, never a guess; a wrong clock silently reorders a paper.
- **Current.** An item whose time axis is in the past is over. The grace buffer
  covers an unsynchronised source clock (a listing stamps wall-clock time) and
  keeps a live item from being dropped early.
- **Clock.** The window and the rankers read this, never the raw payload.

This module is pure: no I/O, no clock of its own (the composer injects `now`).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta

# Which payload key carries the time axis, per item type. A type absent here
# ages like an article (published_at, else first seen). Adding a type is one
# line, and the payload key is then the contract the plugin must satisfy.
EVENT_TIME_KEYS: Mapping[str, str] = {"event": "starts_at"}

# An item whose time axis passed is over once it is this far past. The listing
# stamps the site's wall clock, so a few hours of disagreement are expected:
# we may print a just-finished event, never drop a live one.
ITEM_TIME_GRACE = timedelta(hours=12)


def event_time_key(item_type: str) -> str | None:
    """The payload key that carries this type's time axis, or None."""
    return EVENT_TIME_KEYS.get(item_type)


def parse_event_time(item_type: str, payload: Mapping[str, object]) -> datetime | None:
    """The item's own time, when its type declares one and the payload has it.

    A naive or unparseable value is `None` (it cannot order anything); the
    plugin's own item is still kept, it just ages by `first_seen_at`.
    """
    key = event_time_key(item_type)
    if key is None:
        return None
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def is_current(item_type: str, event_at: datetime | None, now: datetime) -> bool:
    """False only for an item whose own time axis is well past.

    An item with no time axis is always current: it is the caller's pool, and
    the window step decides about it.
    """
    if event_time_key(item_type) is None or event_at is None:
        return True
    return event_at >= now - ITEM_TIME_GRACE


def clock_for(
    item_type: str,
    event_at: datetime | None,
    published_at: datetime | None,
    first_seen_at: datetime,
) -> datetime:
    """The window clock: the item's own time, else `coalesce(published_at, first_seen_at)`.

    Never the fetch time: versions are pruned and re-fetched, so a fresh fetch
    of an old item must not make it look new.
    """
    if event_time_key(item_type) is not None and event_at is not None:
        return event_at
    return published_at or first_seen_at
