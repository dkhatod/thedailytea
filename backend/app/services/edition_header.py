"""The header of a new edition: its number, its calendar day and its source snapshot.

An edition is numbered and dated by the paper, not by the engine that printed it, so
both composers read the same header here rather than each keeping its own copy. The
legacy composer carried these three reads inside `ComposeService.header` until the
curated engine arrived (step 5, `TASK-DK0377`); one home is what keeps a curated paper's
numbering and dating identical to a legacy paper's. The snapshot itself (counts, state
word, deferral) is `edition_counts.frozen_sources`.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime

from app.repositories.editions import EditionReadRepo, PoolCandidate, Profile, Source
from app.services.edition_counts import FRESH_WINDOW as FRESH_WINDOW
from app.services.edition_counts import frozen_sources
from app.services.edition_day import local_date


async def edition_header(
    reads: EditionReadRepo,
    *,
    profile: Profile,
    sources: Sequence[Source],
    pool: Sequence[PoolCandidate],
    refused: Mapping[str, dict[str, int]],
    now: datetime,
    trigger: str = "manual",
    slot: datetime | None = None,
    pinned_timezone: str | None = None,
    credits: Mapping[uuid.UUID, Mapping[str, object]] | None = None,
) -> tuple[int, date, dict[str, dict[str, object]]]:
    """The edition's number, date and source snapshot. Reads only.

    `refused` is what the pool's paywall gate turned away, per source alias
    (`app.core.paywall`); `pending` counts queued stories and `owed_pictures`
    the unmeasured ones, so an omission is named (ADR-0091 am. 03/04).
    """
    number = await reads.next_edition_number(profile.id, user_id=profile.user_id)
    frozen = frozen_sources(sources, pool, refused, now, credits=credits)
    day = local_date(
        now=now,
        schedule=profile.schedule,
        trigger=trigger,
        slot=slot,
        pinned_timezone=pinned_timezone,
    )
    return number, day, frozen
