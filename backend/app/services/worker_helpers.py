"""Small worker reads and enqueue helpers kept out of the tick entry point."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.jobs import INGEST


async def pool_is_empty(
    session: AsyncSession, *, profile_id: uuid.UUID, user_id: uuid.UUID
) -> bool:
    """Whether this paper's pool holds no stored item at all (the empty-pool guard)."""
    row = await session.execute(
        text(
            "SELECT NOT EXISTS ("
            " SELECT 1 FROM items i JOIN paper_sources ps"
            " ON ps.source_id = i.source_id AND ps.user_id = i.user_id"
            " WHERE i.user_id = :u AND ps.paper_id = :p)"
        ),
        {"u": user_id, "p": profile_id},
    )
    return bool(row.scalar_one())


async def queue_ingest(
    session: AsyncSession, *, now: datetime, user_id: uuid.UUID, profile_id: uuid.UUID
) -> None:
    """Queue the background `ingest` job that finishes a manual press's refresh."""
    from app.services.job_enqueue import enqueue

    await enqueue(
        session,
        kind=INGEST,
        user_id=user_id,
        profile_id=profile_id,
        slot="manual",
        run_at=now,
        payload={"trigger": "manual"},
    )


def publish_ingest(*, enabled: bool, now: datetime, user_id: uuid.UUID, profile_id: uuid.UUID):
    """The Jobs port callback that enqueues the refresh inside the publication transaction."""
    if not enabled:
        return None

    async def on_publish(session: AsyncSession) -> None:
        await queue_ingest(session, now=now, user_id=user_id, profile_id=profile_id)

    return on_publish
