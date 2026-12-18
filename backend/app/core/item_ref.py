"""The one candidate shape the pipeline, repositories and curated header share."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.core.itemtime import clock_for


@dataclass(frozen=True, slots=True)
class ItemRef:
    """One candidate: the latest version of an item, in the caller's pool."""

    item_id: uuid.UUID
    item_version_id: uuid.UUID
    canonical_url: str | None
    published_at: datetime | None
    first_seen_at: datetime
    source_alias: str
    kind: str
    # The item's own time, when its type declares an axis (an event's start).
    # None for article-like items and for a drifted payload.
    event_at: datetime | None = None

    @property
    def clock(self) -> datetime:
        """The window clock (docs/composition.md §2 step 2).

        The item's own time axis first, so an upcoming event stays selectable
        in every edition until it starts; else `coalesce(published_at,
        first_seen_at)`.
        """
        return clock_for(self.kind, self.event_at, self.published_at, self.first_seen_at)


__all__ = ["ItemRef"]
