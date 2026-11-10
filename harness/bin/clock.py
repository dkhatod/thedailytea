"""The clock as this harness spells it.

ISO seconds for a record, a UTC date for a filename, an instant for sorting, and a
day count back from today. One spelling each, so `check` and a task file cannot
disagree about which day it is.
"""

from __future__ import annotations

import datetime

UTC = datetime.UTC


def now_iso() -> str:
    return datetime.datetime.now(UTC).isoformat(timespec="seconds")


def today_utc() -> str:
    return datetime.datetime.now(UTC).date().isoformat()


def instant(ts: str) -> float:
    try:
        parsed = datetime.datetime.fromisoformat(ts)
        return parsed.replace(tzinfo=parsed.tzinfo or UTC).timestamp()
    except ValueError:
        return float("-inf")


def days_ago(days: int) -> datetime.date:
    return datetime.datetime.now(UTC).date() - datetime.timedelta(days=days)
