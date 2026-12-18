"""The compose's own shapes: what one composition decided, before a row is written.

Split out of `compose.py` when that module reached its 693-line budget (the page-need join-point
hook needed room there): `Composed` is the record a preview and a compose share, and
`evaluation_key` fingerprints the inputs a decision was made under. Re-exported by `compose`.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, tzinfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schedule import parse_timezone
from app.repositories.editions import Profile
from app.repositories.errors import NotFoundError
from app.repositories.profiles import ProfileRepository


@dataclass(frozen=True)
class Composed:
    """Everything one compose decided, before a single row is written.

    `compose()` is `persist(plan())`. A preview stops after `plan()`, so the
    page it draws is the page the scheduler would make, from the same reads and
    the same solver, with no edition, no cut and no seen row written.
    """

    edition_id: uuid.UUID
    profile_id: uuid.UUID
    user_id: uuid.UUID
    number: int
    local_date: date
    composed_at: datetime
    trigger: str
    frozen_layout: Mapping[str, object]
    frozen_sources: Mapping[str, object]
    composer_version: str
    item_rows: list[dict[str, object]]
    cut_rows: list[dict[str, object]]
    seen_rows: list[dict[str, object]]
    window_cuts: int
    seen_cuts: int
    page_count: int
    # Stories a sketch had to leave off the paper's last page. A real compose
    # refuses this (`EditionPageLimitError`); a shape reports it, because the
    # answer to "how full could this be" may honestly be "fuller than the paper".
    ceiling_cuts: int
    geometry: Mapping[str, object]
    type_spec: Mapping[str, object]
    # Per section: the pages it may spend, the pages it spent, what it placed and
    # what its sources held (docs/paper-flow-design.md §5). The preview reads it
    # to tell a quiet section from a broken source; a stored edition ignores it.
    fill: tuple[Mapping[str, object], ...] = ()
    # One line per quiet section, where the composer charged it (ADR-0047). The
    # stored edition prints them, so a reader of a past paper also learns that
    # Books had nothing, instead of wondering where it went.
    notes: tuple[Mapping[str, object], ...] = ()
    # The engine's plan, stored beside the layout the reader draws (ADR-0082,
    # ADR-0089 §4). The legacy engine keeps none, and that absence is what makes
    # `composer_version` a checkable claim instead of a label.
    composer_plan: Mapping[str, object] | None = None
    # A curated edition's page plans, one per frame (ADR-0089 §3). They are written
    # with the edition and never updated; the legacy engine keeps none, because its
    # page is `frozen_layout`.
    page_plans: Mapping[str, Mapping[str, object]] | None = None
    # Why this edition's engine composed it, as `{kind, code, params}`. A
    # fallback records `composer` / `fell-back` here; a new engine that composed
    # the paper records nothing, because the plan is its record.
    composer_reasons: tuple[Mapping[str, object], ...] = ()
    # Fingerprint of the effective inputs this edition was decided under
    # (layout + per-source priority): the evidence key its qualification
    # decisions are stored under (slice B3). "" = not fingerprinted (direct
    # constructions in tests/tools write no decisions).
    evaluation_key: str = ""

    @property
    def item_version_ids(self) -> tuple[uuid.UUID, ...]:
        """The versions the page prints, in no particular order."""
        return tuple(
            version
            for version in (row.get("item_version_id") for row in self.item_rows)
            if isinstance(version, uuid.UUID)
        )


async def _owner_timezone(session: AsyncSession, profile: Profile) -> tzinfo | None:
    """The owner's timezone, so the agenda groups by their day (design §5.6).

    `users.timezone` is the authority, read through the already-scoped
    repository. A profile's schedule copy may be stale; it is no longer read.
    The answer is frozen with the edition: a past edition never re-groups.
    """
    try:
        name = await ProfileRepository(session, user_id=profile.user_id).owner_timezone()
        return parse_timezone(name)
    except (NotFoundError, ValueError):
        return None


def evaluation_key(
    frozen_layout: Mapping[str, object], frozen_sources: Mapping[str, object]
) -> str:
    """Fingerprint of the inputs this decision was made under (slice B3).

    Layout plus each source's identity and priority — the per-paper choices
    a reader can change between editions. Volatile snapshot fields (pool
    freshness, paywall counts) are excluded: they describe the material,
    not the instructions, and including them would mint a new key for
    unchanged instructions every day.
    """
    sources = {
        alias: {"source_id": entry.get("source_id"), "priority": entry.get("priority")}
        for alias, entry in sorted(frozen_sources.items())
        if isinstance(entry, Mapping)
    }
    payload = json.dumps(
        {"layout": frozen_layout, "sources": sources},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()
