"""Per-source owed counts for the edition's frozen source snapshot (ADR-0091 am. 03).

The pool already says what a source still owes: a queued story is `story.state ==
"capped"`, and an unmeasured picture is an address `picture_owed_walk` names. Counting
them here keeps `edition_header` inside its budget and states the omission instead of
hiding it.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta

from app.core.item_ref import ItemRef
from app.repositories.edition_sources import Source
from app.repositories.editions import PoolCandidate
from app.services.picture_owed_walk import owed_addresses
from app.services.source_state import persisted_state

#: "Fresh" for the source snapshot: the source produced something within a day.
FRESH_WINDOW = timedelta(hours=24)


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


def frozen_sources(
    sources: Sequence[Source],
    pool: Sequence[PoolCandidate],
    refused: Mapping[str, dict[str, int]],
    now: datetime,
    *,
    credits: Mapping[uuid.UUID, Mapping[str, object]] | None = None,
) -> dict[str, dict[str, object]]:
    """The edition's frozen source snapshot: counts, state word, reason and next check.

    A source with no claim at all keeps the base shape; a queued story (`pending`), an
    unmeasured picture (`owed_pictures`), a paywall refusal (`paywall`) or a deferral
    (`state`/`reason`/`next_check_at`, from `source_state.next_fetch_at`) are named, never
    silent (ADR-0091 am. 03, am. 04).
    """
    pool_by_source: dict[str, list[ItemRef]] = {}
    for candidate in pool:
        pool_by_source.setdefault(candidate.ref.source_alias, []).append(candidate.ref)
    pending, owed_pictures = source_counts(pool)
    out: dict[str, dict[str, object]] = {}
    for source in sources:
        waiting = pending.get(source.alias, 0)
        owed = owed_pictures.get(source.alias, 0)
        state, reason = persisted_state(
            last_status=source.last_status,
            last_error=source.last_error,
            next_fetch_at=source.next_fetch_at,
            pending=waiting,
            owed_pictures=owed,
            now=now,
        )
        due = source.next_fetch_at is not None and source.next_fetch_at > now
        out[source.alias] = {
            "source_id": str(source.source_id),
            **({"plugin_id": source.plugin_id} if source.plugin_id else {}),
            "name": source.name,
            **({"stated_name": source.stated_name} if source.stated_name else {}),
            **(
                {"credit": dict(credits[source.source_id])}
                if credits and source.source_id in credits
                else {}
            ),
            "priority": source.priority,
            "fresh": any(
                ref.clock >= now - FRESH_WINDOW for ref in pool_by_source.get(source.alias, [])
            ),
            **({"paywall": refused[source.alias]} if source.alias in refused else {}),
            **({"pending": waiting} if waiting else {}),
            **({"owed_pictures": owed} if owed else {}),
            "state": state,
            **({"reason": reason} if reason is not None else {}),
            **(
                {"next_check_at": source.next_fetch_at.isoformat()}
                if due and source.next_fetch_at is not None
                else {}
            ),
        }
    return out
