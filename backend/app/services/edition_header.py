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
    frozen_sources: dict[str, dict[str, object]] = {
        source.alias: {
            "source_id": str(source.source_id),
            "name": source.name,
            "priority": source.priority,
            "fresh": any(
                ref.clock >= now - FRESH_WINDOW for ref in pool_by_source.get(source.alias, [])
            ),
            **({"paywall": refused[source.alias]} if source.alias in refused else {}),
            **({"pending": pending[source.alias]} if source.alias in pending else {}),
            **(
                {"owed_pictures": owed_pictures[source.alias]}
                if source.alias in owed_pictures
                else {}
            ),
        }
        for source in sources
    }
    return number, local_date(now, profile.schedule), frozen_sources
