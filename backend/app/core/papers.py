"""Default paper values: name, default window and default schedule."""

from __future__ import annotations

from typing import Any

DEFAULT_PAPER_NAME = "My paper"

#: Default look-back for a section that names no window. One week: long enough
#: that a first paper is not empty, short enough that it is still news.
DEFAULT_WINDOW = "7d"

# Weekdays at 07:00 in the owner's timezone, the shape
# `app.core.schedule.compute_next_compose_at` reads (ISO weekdays 1-7).
DEFAULT_DAYS = [1, 2, 3, 4, 5]
DEFAULT_TIME = "07:00"


def default_schedule(timezone: str) -> dict[str, Any]:
    """The default paper's schedule, in the owner's IANA timezone.

    The timezone also sets each edition's `local_date`, so it must be the
    user's, not the instance's.
    """
    return {"schema": 1, "days": list(DEFAULT_DAYS), "time": DEFAULT_TIME, "timezone": timezone}
