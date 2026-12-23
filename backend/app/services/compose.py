"""Curated edition composition: the run, and the order of its phases.

`ComposeService.compose()` captures the paper's owned inputs in one short read, computes the
plans and precompressed wire slices outside the database transaction, then locks the owned paper,
rechecks the publication key, number and decision inputs, and inserts the bundle atomically or
discards stale work within a bounded budget. The session's transaction belongs to the caller at
the final publication step; the capture read is released before CPU work.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.compose_families import OnStage
from app.curated.contracts.style import Style
from app.repositories.editions import EditionReadRepo
from app.services.compose_key import evaluation_key as evaluation_key
from app.services.composed import Composed as Composed


class ComposeService:
    """Composes one edition for one paper. Persistence stays inside the caller's transaction."""

    def __init__(
        self,
        session: AsyncSession,
        on_stage: OnStage | None = None,
        user_id: uuid.UUID | None = None,
    ) -> None:
        self._session = session
        self._reads = EditionReadRepo(session)
        self._on_stage = on_stage
        self._user_id = user_id

    @property
    def reads(self) -> EditionReadRepo:
        """The compose reads."""
        return self._reads

    async def compose(
        self,
        profile_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
        now: datetime,
        trigger: str,
        request_key: str | None = None,
        after_plan: Callable[[Composed], Awaitable[None]] | None = None,
        slot: datetime | None = None,
        pinned_timezone: str | None = None,
        fence: tuple[int, str, int] | None = None,
        on_publish: Callable[[AsyncSession], Awaitable[None]] | None = None,
    ) -> uuid.UUID:
        """Compose one edition and publish it atomically, retrying stale captured work."""
        from app.services.compose_publication import compose_once

        return await compose_once(
            self,
            profile_id,
            user_id=user_id,
            now=now,
            trigger=trigger,
            request_key=request_key,
            after_plan=after_plan,
            slot=slot,
            pinned_timezone=pinned_timezone,
            fence=fence,
            on_publish=on_publish,
        )

    async def plan(
        self,
        profile_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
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
        """Decide the curated edition. Reads only: no row is written."""
        from app.services.compose_publication import plan_once

        return await plan_once(
            self,
            profile_id,
            user_id=user_id,
            now=now,
            trigger=trigger,
            slot=slot,
            pinned_timezone=pinned_timezone,
            layout=layout,
            fullest=fullest,
            sketch=sketch,
            subject=subject,
            followed=followed,
        )
