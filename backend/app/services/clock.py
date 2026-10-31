"""The one clock: everything that needs the current time takes it as a `now`.

A service or job that accepts `now: Callable[[], datetime]` is testable and
deterministic; this is the default they share. One definition, so the two
services that used to each carry a private copy cannot drift.
"""

from __future__ import annotations

import datetime as dt


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)
