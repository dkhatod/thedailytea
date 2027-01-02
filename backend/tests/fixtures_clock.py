"""Pin the press clock away from the default paper's due window.

`api` and `work_tick` otherwise share the wall clock. On weekdays 06:45-07:00 UTC
the default 07:00 paper slot is inside the scheduler lead, so an unrelated test's
tick enqueues a scheduled compose for its user and claims that instead of the
job under test. Tests marked with `pin_press_clock` use one fixed clock instant
outside that window; it stays near the real instant so relative fixture times
remain valid, and advances one microsecond per read so editions keep their order.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest

from app.core.papers import default_schedule
from app.core.scheduler_policy import DEFAULT_POLICY
from app.curated.contracts.schedule import compute_next_compose_at


def _pinned_now() -> datetime:
    now = datetime.now(UTC).replace(microsecond=0)
    slot = compute_next_compose_at(default_schedule("UTC"), now)
    if slot is not None and slot <= now + DEFAULT_POLICY.lead:
        return slot + timedelta(seconds=1)
    return now


@pytest.fixture()
def pin_press_clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    base = _pinned_now()
    ticks = (base + timedelta(microseconds=step) for step in count())

    def now(_self: object) -> datetime:
        return next(ticks)

    monkeypatch.setattr("app.services.clock.SystemClock.now", now)
    yield
