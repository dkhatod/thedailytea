"""Default paper values and the shipped `front_page` layout preset.

`get_or_create_default` uses this preset for the user's first paper. Presets are
copied into each paper as user-owned JSON and can then be edited independently.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

DEFAULT_PAPER_NAME = "My paper"

# Selects by type, never by alias, so it works for a brand-new user
# (docs/layout-and-rendering.md §3).
#: Default look-back for a section that names no window. One week: long enough
#: that a first paper is not empty, short enough that it is still news.
DEFAULT_WINDOW = "7d"

DEFAULT_LAYOUT: dict[str, Any] = {
    "schema": 3,
    "name": "Front page",
    # A new paper fills its pages with what its sections selected: a story past
    # a section's allowance continues at the back instead of being cut
    # (ADR-0047). A paper saved before this key keeps "strict".
    "overflow": "continue",
    "sections": [
        {
            # The front page is two modules: the story that opens the paper, set
            # wide with a display headline, and a rail of short items beside it
            # (docs/paper-page-design.md, docs/mockups/reader/newspaper-front-page.html).
            "key": "front",
            "title": "Front Page",
            "span": 12,
            "style": "lead",
            "pages": 1,
            "window": DEFAULT_WINDOW,
            "rank": "newest_first",
            "cap": 20,
            "empty": "Nothing new since your last edition.",
            "blocks": [
                {"key": "lead", "style": "lead", "max": 1},
                {"key": "rail", "style": "brief", "max": 4},
            ],
        },
        {
            # What the front page did not take still prints: no item is lost to
            # the front page's caps.
            "key": "latest",
            "title": "Latest",
            "span": 12,
            "style": "list",
            "window": DEFAULT_WINDOW,
            "rank": "newest_first",
            "cap": 20,
            "empty": "Nothing else in this window.",
        },
    ],
}

LAYOUT_PRESETS: dict[str, dict[str, Any]] = {"front_page": DEFAULT_LAYOUT}


def layout_preset(preset_id: str) -> dict[str, Any]:
    """Return an independent copy of a named layout preset."""
    try:
        return deepcopy(LAYOUT_PRESETS[preset_id])
    except KeyError as exc:
        raise ValueError(f"unknown layout preset: {preset_id}") from exc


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
