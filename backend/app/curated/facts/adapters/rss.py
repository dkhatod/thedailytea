"""A feed entry: the publisher's full text in `content:encoded` when it sends one.

Measured on the store (15 Nov 2026): 150 of 150 RSS versions carry a body, and
the longest is 13,077 words, so an RSS item is an article, not always a summary.
The feed states no size for any picture (0 of 17 lead, 0 of 35 body pictures),
and no video length, series or episode.
"""

from __future__ import annotations

from app.curated.facts.adapters.feed import feed_draft
from app.curated.facts.adapter_types import Draft, StoredVersion

PLUGIN = "rss"


def draft(version: StoredVersion) -> Draft:
    """An RSS item: the stored body is the text the publisher sent."""
    return feed_draft(version, whole=None)
