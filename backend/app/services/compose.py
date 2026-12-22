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

import uuid
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.compose_families import OnStage
from app.curated.contracts.style import Style
from app.repositories.editions import (
    EditionReadRepo,
    EditionWriteRepo,
)
from app.repositories.page_plans import EditionPagePlanRepo
from app.services import curated_compose
from app.services.compose_key import evaluation_key as evaluation_key
from app.services.composed import Composed as Composed
from app.services.edition_writer import write_edition


class ComposeService:
    """Composes one edition for one paper. The session's transaction is the
    caller's; `compose()` writes everything and returns the edition id."""

    def __init__(self, session: AsyncSession, on_stage: OnStage | None = None) -> None:
        self._session = session
        self._reads = EditionReadRepo(session)
        self._writes = EditionWriteRepo(session)
        self._on_stage = on_stage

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
        after_plan: Callable[[Composed], Awaitable[None]] | None = None,
        slot: datetime | None = None,
        pinned_timezone: str | None = None,
    ) -> uuid.UUID:
        """Compose one edition and write it.

        `request_key` names the publication act (the worker passes its job
        id): a retry of the same act returns the prior edition instead of
        printing a second issue (slice C). Without a key, every call is its
        own act, as before. `slot` is the intended schedule slot for
        scheduled/catch-up editions (D2-A); `pinned_timezone` keeps a claimed
        job's paper-zone snapshot under captured facts.
        """
        if request_key is not None:
            profile = await self._reads.lock_profile(profile_id)
            prior = await self._writes.find_publication(
                user_id=profile.user_id, profile_id=profile_id, request_key=request_key
            )
            if prior is not None:
                return prior
        composed = await self.plan(
            profile_id, now=now, trigger=trigger, slot=slot, pinned_timezone=pinned_timezone
        )
        if after_plan is not None:
            await after_plan(composed)
        return await self.persist(composed, request_key=request_key)

    async def plan(
        self,
        profile_id: uuid.UUID,
        *,
        now: datetime,
        trigger: str,
        slot: datetime | None = None,
        pinned_timezone: str | None = None,
        layout: Mapping[str, object] | None = None,
        fullest: bool = False,
        sketch: bool = False,
        subject: str | None = None,
        followed: Style | None = None,
    ) -> Composed:
        """Decide the curated edition. Reads only: no row is written.

        The preview endpoint stops here, so a change to the engine reaches the
        reader's preview and the printed paper at the same moment. `fullest`
        asks what one desk looks like when it is full and needs that desk named;
        `today` is the paper as it stands. A draft `layout` and a `sketch` are
        legacy questions the curated engine never answers, so each is refused
        with a `{kind, code, params}` reason (never a silent fallback), as is
        `fullest` without a desk. `followed` is an already-read style.
        """
        if sketch:
            raise curated_compose.CuratedQuestionRefused("sketch")
        if layout is not None:
            raise curated_compose.CuratedQuestionRefused("layout")
        if fullest and subject is None:
            raise curated_compose.CuratedQuestionRefused("fullest")
        profile = await self._reads.lock_profile(profile_id)
        desk = subject if fullest else None
        run = await curated_compose.CuratedComposeService(
            self._session, user_id=profile.user_id
        ).run(
            profile,
            now=now,
            fullest_desk=desk,
            on_stage=self._on_stage,
            followed=followed,
            trigger=trigger,
            slot=slot,
            pinned_timezone=pinned_timezone,
        )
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
            # it was cut on.
            frozen_layout=run.frozen_layout,
            frozen_sources=run.frozen_sources,
            composer_version=run.version,
            item_rows=curated_compose.item_rows(
                edition_id=run.edition_id, user_id=profile.user_id, plans=plans
            ),
            # A curated edition cuts nothing and claims no seen item: the editor's own
            # history is its memory (last week's paper and reads), not a watermark.
            cut_rows=[],
            window_cuts=0,
            seen_cuts=0,
            page_count=run.page_count,
            ceiling_cuts=0,
            geometry={},
            type_spec={},
            composer_plan=curated_compose.composer_plan(plans, run.left_out),
            font_records=run.font_records,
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
