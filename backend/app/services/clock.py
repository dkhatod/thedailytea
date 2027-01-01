"""The one press clock: every time-dependent decision takes its instant from here.

Production reads the server's UTC wall time through `SystemClock`. A request,
worker tick or transaction captures `clock.now()` once and passes that instant
inward, so scheduling, status, edition date and Home observation time cannot
disagree with each other. Tests inject a `FixedClock` / `SteppingClock` via
`create_app(..., clock=...)` or `work_tick(now=...)`.

`utcnow` remains the default callable for services that already take
`now: Callable[[], datetime]`; it is a thin alias over the same system clock.
"""

from __future__ import annotations

import datetime as dt
from typing import Protocol


class Clock(Protocol):
    """An injectable source of the current UTC instant."""

    def now(self) -> dt.datetime: ...


class SystemClock:
    """The production press clock: the server's real UTC time."""

    def now(self) -> dt.datetime:
        return dt.datetime.now(dt.UTC)


SYSTEM_CLOCK: Clock = SystemClock()


def utcnow() -> dt.datetime:
    return SYSTEM_CLOCK.now()


def resolve_now(now: dt.datetime | None) -> dt.datetime:
    """The caller's captured instant, or the system clock when none was passed."""
    return now if now is not None else SYSTEM_CLOCK.now()
