"""Per-source owed counts for the edition's frozen source snapshot (ADR-0091 am. 03).

The pool already says what a source still owes: a queued story is `story.state ==
"capped"`, and an unmeasured picture is an address `picture_owed_walk` names. Counting
them here keeps `edition_header` inside its budget and states the omission instead of
hiding it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.repositories.editions import PoolCandidate
from app.services.picture_owed_walk import owed_addresses


def source_counts(pool: Sequence[PoolCandidate]) -> tuple[dict[str, int], dict[str, int]]:
    """`(pending stories, owed pictures)` by source alias, only nonzero entries."""
    pending: dict[str, int] = {}
    owed_pictures: dict[str, int] = {}
    for candidate in pool:
        alias = candidate.ref.source_alias
        story = candidate.payload.get("story")
        if isinstance(story, Mapping) and story.get("state") == "capped":
            pending[alias] = pending.get(alias, 0) + 1
        owed = len(owed_addresses(candidate.payload))
        if owed:
            owed_pictures[alias] = owed_pictures.get(alias, 0) + owed
    return pending, owed_pictures
