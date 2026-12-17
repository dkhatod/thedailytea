"""The header of a new edition: its number, its calendar day and its source snapshot.

An edition is numbered and dated by the paper, not by the engine that printed it, so
both composers read the same header here rather than each keeping its own copy. The
legacy composer carried these three reads inside `ComposeService.header` until the
curated engine arrived (step 5, `TASK-DK0377`); one home is what keeps a curated paper's
numbering and dating identical to a legacy paper's.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta

from app.composition.pipeline import ItemRef
from app.repositories.editions import EditionReadRepo, PoolCandidate, Profile, Source
from app.services.edition_counts import source_counts
from app.services.edition_day import local_date
from app.services.source_state import persisted_state

#: "Fresh" for the source snapshot: the source produced something within a day.
FRESH_WINDOW = timedelta(hours=24)


async def edition_header(
    reads: EditionReadRepo,
    *,
    profile: Profile,
    sources: Sequence[Source],
    pool: Sequence[PoolCandidate],
    refused: Mapping[str, dict[str, int]],
    now: datetime,
) -> tuple[int, date, dict[str, dict[str, object]]]:
    """The edition's number, date and source snapshot. Reads only.

    `refused` is what the pool's paywall gate turned away, per source alias
    (`app.composition.paywall`): the count is frozen here because the items
    behind it are, by design, not in the edition. A source with no claim at
    all is absent from it, so an ordinary feed's snapshot is unchanged.
    `pending` counts stories queued for a later fetch and `owed_pictures` the
    pictures still awaiting a measurement, so an omission is named (ADR-0091 am.03).
    """
    number = await reads.next_edition_number(profile.id)
    pool_by_source: dict[str, list[ItemRef]] = {}
    for candidate in pool:
        pool_by_source.setdefault(candidate.ref.source_alias, []).append(candidate.ref)
    pending, owed_pictures = source_counts(pool)

    def source_row(source: Source) -> dict[str, object]:
        waiting = pending.get(source.alias, 0)
        owed = owed_pictures.get(source.alias, 0)
        state, reason = persisted_state(
            last_status=None,
            last_error=None,
            next_fetch_at=source.next_fetch_at,
            pending=waiting,
            owed_pictures=owed,
            now=now,
        )
        due = source.next_fetch_at is not None and source.next_fetch_at > now
        return {
            "source_id": str(source.source_id),
            "name": source.name,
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

    frozen_sources: dict[str, dict[str, object]] = {
        source.alias: source_row(source) for source in sources
    }
    return number, local_date(now, profile.schedule), frozen_sources
