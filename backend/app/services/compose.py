"""Curated edition composition: the run, and the order of its phases.

`ComposeService.compose()` is `persist(plan())`. One `compose()` call is ONE
transaction: a failure rolls back everything (no half-written editions).
The compose service is curated-only (ADR-0088 amendment 09): the legacy engine
and its draft-layout/sketch preview questions are gone. A caller that asks for
a draft `layout` or a `sketch` is refused with a structured
`{kind, code, params}` reason instead of silently falling back. Old stored
legacy editions stay inert; nothing recomposes them.

`plan()` reads only: the preview endpoint stops there and writes nothing.
Persistence lives in `app.repositories.editions` (`EditionReadRepo` /
`EditionWriteRepo`); the column values live in `edition_writer`, and the
repository owns the statements. The service never commits: the caller (worker,
tests) owns the transaction. Determinism: `now` is injected once per compose and
used everywhere.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.editions import (
    EditionReadRepo,
    EditionWriteRepo,
    Profile,
)
from app.repositories.page_plans import EditionPagePlanRepo
from app.services import curated_compose
from app.services.edition_writer import write_edition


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
    # Why this edition's engine composed it, as `{kind, code, params}`. No writer
    # fills it since the legacy fallback was deleted (S2); the column stays NULL
    # until S3 (migration 0043) drops it.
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


class ComposeService:
    """Composes one edition for one paper. The session's transaction is the
    caller's; `compose()` writes everything and returns the edition id."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._reads = EditionReadRepo(session)
        self._writes = EditionWriteRepo(session)

    @property
    def reads(self) -> EditionReadRepo:
        """The compose reads."""
        return self._reads

    async def compose(
        self,
        profile_id: uuid.UUID,
        *,
        now: datetime,
        trigger: str,
        request_key: str | None = None,
    ) -> uuid.UUID:
        """Compose one edition and write it.

        `request_key` names the publication act (the worker passes its job
        id): a retry of the same act returns the prior edition instead of
        printing a second issue (slice C). Without a key, every call is its
        own act, as before.
        """
        return await self.persist(
            await self.plan(profile_id, now=now, trigger=trigger), request_key=request_key
        )

    async def plan(
        self,
        profile_id: uuid.UUID,
        *,
        now: datetime,
        trigger: str,
        layout: Mapping[str, object] | None = None,
        fullest: bool = False,
        sketch: bool = False,
        subject: str | None = None,
    ) -> Composed:
        """Decide the curated edition. Reads only: no row is written.

        The preview endpoint stops here, so a change to the engine reaches the
        reader's preview and the printed paper at the same moment. `fullest`
        asks what one desk looks like when it is full and needs that desk named;
        `today` is the paper as it stands. A draft `layout` and a `sketch` are
        legacy questions the curated engine never answers, so each is refused
        with a `{kind, code, params}` reason (never a silent fallback), as is
        `fullest` without a desk. A `composer='legacy'` profile also composes
        curated: the legacy engine is deleted (S2) and migration 0043 (S3)
        drops the inert flag.
        """
        if sketch:
            raise curated_compose.CuratedQuestionRefused("sketch")
        if layout is not None:
            raise curated_compose.CuratedQuestionRefused("layout")
        if fullest and subject is None:
            raise curated_compose.CuratedQuestionRefused("fullest")
        profile = await self._reads.lock_profile(profile_id)
        desk = subject if fullest else None
        return await self._curated(profile, now=now, trigger=trigger, fullest_desk=desk)

    async def _curated(
        self, profile: Profile, *, now: datetime, trigger: str, fullest_desk: str | None = None
    ) -> Composed:
        """Decide a curated edition, and hand it to the same writer a legacy one uses.

        The engine's refusal is not caught: a curated paper that cannot be printed fails
        the job with its reason (ADR-0089 §2). A legacy edition under a `curated` flag
        would claim an engine that did not draw it, which is worse than no edition.
        """
        run = await curated_compose.CuratedComposeService(
            self._session, user_id=profile.user_id
        ).run(profile, now=now, fullest_desk=fullest_desk)
        plans = run.plans
        return Composed(
            edition_id=run.edition_id,
            profile_id=profile.id,
            user_id=profile.user_id,
            number=run.number,
            local_date=run.local_date,
            composed_at=now,
            trigger=trigger,
            # A curated edition has no legacy layout to freeze, so it freezes the style
            # it was cut on; `layout_schema` stays NULL because no `schema` key is there.
            frozen_layout=run.frozen_layout,
            frozen_sources=run.frozen_sources,
            composer_version=run.version,
            item_rows=curated_compose.item_rows(
                edition_id=run.edition_id, user_id=profile.user_id, plans=plans
            ),
            # A curated edition cuts nothing and claims no seen item: the editor's own
            # history is its memory (last week's paper and reads), not a watermark.
            cut_rows=[],
            seen_rows=[],
            window_cuts=0,
            seen_cuts=0,
            page_count=run.page_count,
            ceiling_cuts=0,
            geometry={},
            type_spec={},
            composer_plan=curated_compose.composer_plan(plans, run.left_out),
            page_plans=curated_compose.stored_plans(plans),
            evaluation_key=evaluation_key(run.frozen_layout, run.frozen_sources),
        )

    async def persist(self, composed: Composed, *, request_key: str | None = None) -> uuid.UUID:
        """Write a decided edition. One transaction, as before: a crash before
        the commit loses the whole edition; the caller commits or rolls back.

        A retry of an already-committed act (same `request_key`) returns the
        prior edition before any write: nothing is written.
        """
        if request_key is not None:
            prior = await self._writes.find_publication(
                user_id=composed.user_id, profile_id=composed.profile_id, request_key=request_key
            )
            if prior is not None:
                return prior
        edition_id = await write_edition(
            self._writes,
            composed,
            page_plans=EditionPagePlanRepo(self._session, user_id=composed.user_id),
        )
        if request_key is not None:
            await self._writes.record_publication(
                user_id=composed.user_id,
                profile_id=composed.profile_id,
                request_key=request_key,
                edition_id=edition_id,
            )
        return edition_id
