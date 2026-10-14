"""The default paper (stand-in for the onboarding story, docs/onboarding.md §2).

STAND-IN: the onboarding sub-project owns paper creation from presets
(`front_page`, `single_column`, `compact`). Until it lands, a user who has no
paper gets this one the first time they add a source or open their paper.
Replace the constants with the `front_page` preset when presets exist; keep
the get-or-create entry point (`app.services.papers.get_or_create_default`).
"""

from __future__ import annotations

from typing import Any

DEFAULT_PAPER_NAME = "My paper"

# Selects by type, never by alias, so it works for a brand-new user
# (docs/layout-and-rendering.md §3).
DEFAULT_LAYOUT: dict[str, Any] = {
    "schema": 1,
    "name": "Front page",
    "sections": [
        {
            "key": "latest",
            "title": "Latest",
            "span": 12,
            "style": "list",
            "feed": {"types": ["article"]},
            "window": "7d",
            "rank": "newest_first",
            "cap": 20,
            "empty": "Nothing new since your last edition.",
        }
    ],
}

# Weekdays at 07:00 in the owner's timezone, the shape
# `app.services.compose.compute_next_compose_at` reads (ISO weekdays 1-7).
DEFAULT_DAYS = [1, 2, 3, 4, 5]
DEFAULT_TIME = "07:00"


def default_schedule(timezone: str) -> dict[str, Any]:
    """The default paper's schedule, in the owner's IANA timezone.

    The timezone also sets each edition's `local_date`, so it must be the
    user's, not the instance's.
    """
    return {"schema": 1, "days": list(DEFAULT_DAYS), "time": DEFAULT_TIME, "timezone": timezone}
