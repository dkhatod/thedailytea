"""How old a claim is, in the words a lane reads: the age, the clock, the far end.

Split out of `scripts/lanes.py` when that file passed its 700-line budget: these answer "how long
have I held this, and when does it lapse" for every command, and they depend on nothing else.

`Claim` is deliberately re-declared as a dict alias rather than imported: this module must stay
importable by `lanes.py` without a cycle.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

Claim = dict[str, Any]
#: A live claim this close to its TTL is still holding, and about to hold nothing.
EXPIRY_WARN_MIN = 10.0


def minutes_since(started: str) -> float:
    """How long ago a claim started; a clock that cannot be read counts as infinitely old."""
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return float("inf")
    return (dt.datetime.now() - start).total_seconds() / 60


def age(minutes: float) -> str:
    """The age a lane reads: how long they have held it, not only that they hold it."""
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{int(minutes)}m ago"
    if minutes < 60 * 24:
        hours, rest = divmod(int(minutes), 60)
        return f"{hours}h {rest}m ago" if rest else f"{hours}h ago"
    days, rest = divmod(int(minutes), 60 * 24)
    return f"{days}d {rest}h ago" if rest else f"{days}d ago"


def clock(started: str) -> str:
    """When it started, as a wall clock: the time today, the date and time otherwise."""
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return "an unreadable time"
    if start.date() == dt.date.today():
        return start.strftime("%H:%M")
    return start.strftime("%Y-%m-%d %H:%M")


def expiry(started: str, ttl: float) -> str:
    """When a claim stops holding, in the same clock it started in.

    The row printed `since 03:33` and never the other end, so a lane could not see that a 90
    minute claim would lapse before the work did; two claims expired mid-change in one night
    and protected nothing. Which end of the interval a lane needs is the one it is not at.
    """
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return "an unreadable time"
    return clock((start + dt.timedelta(minutes=ttl)).isoformat())


def expiring(claim: Claim, ttl: float) -> str:
    """The warning line for a live claim that lapses within `EXPIRY_WARN_MIN`, or nothing.

    Two lanes lost the protection of a claim mid-change in one night, one after five minutes of
    work: `--check` printed `since 03:12 (78m ago)` and never the other end of the interval, so
    nothing said the clock was about to run out. Advisory like the rest of the ledger: the path
    is still held, and the holder is the one who can restart the clock.
    """
    left = ttl - minutes_since(claim["started"])
    if left > EXPIRY_WARN_MIN:
        return ""
    return (
        f"expiring: {claim['lane']}'s claim lapses in {max(round(left), 0)} min "
        f"(expires {expiry(claim['started'], ttl)}) - "
        "release and re-claim to restart the clock"
    )
