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

# No scheduled editions: `next_compose_at` stays NULL, so only "generate now"
# composes this paper until the scheduler story sets real times.
DEFAULT_SCHEDULE: dict[str, Any] = {"schema": 1, "days": [], "time": "07:00"}
