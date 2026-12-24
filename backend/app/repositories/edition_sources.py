"""The source a paper composes from, as the edition read returns it.

One row shape, apart from the repository that reads it: a source's name, alias, priority
and tags, plus the two things *this paper* states about it — its desk (ADR-0092) and its
treatment (migration 0022, `editor.treatment`). Splitting it out keeps
`repositories/editions.py` inside its budget as the paper-scoped settings grow.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Source:
    """One source of one paper: what it is, and what the reader made of it."""

    source_id: uuid.UUID
    name: str
    alias: str
    priority: int
    # The source's own tags, which a section's `feed.tags` matches. They are
    # configuration, not the name: a section routes a source by what it is,
    # never by the letters of what it is called.
    tags: tuple[str, ...]
    plugin_id: str | None = None
    desk: str | None = None
    # The reader's treatment of this source in this paper, or `None` (migration 0022).
    treatment: str | None = None
    # The publisher's own words, lifted from the feed's title (ADR-0095 §2). Never the
    # owner's label; `None` means the source has stated no name yet.
    stated_name: str | None = None
    last_status: str | None = None
    last_error: str | None = None
    # The worker's next attempt for this source (`source_state.next_fetch_at`): set by a
    # deadline deferral or a queued story's earliest check, so the edition can name it.
    next_fetch_at: datetime | None = None
