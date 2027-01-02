"""The default paper's schedule is one the scheduler can read (no database)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.core.papers import default_schedule
from app.curated.contracts.schedule import compute_next_compose_at


@pytest.mark.parametrize("timezone", ["UTC", "America/New_York", "Asia/Kolkata"])
def test_default_schedule_has_a_next_slot(timezone: str) -> None:
    """`compute_next_compose_at` returns None (and logs "malformed") for a
    schedule it cannot read, so this pins the default to its format."""
    now = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
    slot = compute_next_compose_at(default_schedule(timezone), now)
    assert slot is not None
    assert slot > now


def test_default_schedule_carries_the_owners_timezone() -> None:
    assert default_schedule("Europe/London")["timezone"] == "Europe/London"


def test_default_schedule_is_a_fresh_copy() -> None:
    """Callers may store and mutate it; the module default must not change."""
    first = default_schedule("UTC")
    first["days"].append(6)
    assert default_schedule("UTC")["days"] == [1, 2, 3, 4, 5]
