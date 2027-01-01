"""One compose job's publication call: after-plan pictures and in-transaction enqueue."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.services.compose import ComposeService
from app.services.picture_page_need import page_need_hook
from app.services.worker_helpers import publish_ingest
from app.worker_jobs import _dating, _Job


class _Recorder(Protocol):
    @property
    def sink(self) -> Callable[[str, int], None] | None: ...

    def stage(self, name: str, since: float, outcome: str) -> None: ...


async def publish_composed(
    session: AsyncSession,
    *,
    job: _Job,
    user_id: uuid.UUID,
    wid: str,
    attempt: int,
    now: datetime,
    trigger: str,
    http: object,
    rec: _Recorder,
    refreshing: bool,
    session_factory: async_sessionmaker,
) -> uuid.UUID:
    hook = (
        page_need_hook(
            session,
            user_id=user_id,
            http=http,
            record=rec.stage,
            session_factory=session_factory,
        )
        if job.first_edition
        else None
    )
    on_publish = publish_ingest(
        enabled=job.trigger == "manual" and not refreshing,
        now=now,
        user_id=user_id,
        profile_id=job.profile_id,
    )
    return await ComposeService(session, on_stage=rec.sink).compose(
        job.profile_id,
        user_id=user_id,
        now=now,
        trigger=trigger,
        **_dating(job, trigger),
        request_key=f"job:{job.id}",
        after_plan=hook,
        fence=(job.id, wid, attempt),
        on_publish=on_publish,
    )
