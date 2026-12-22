"""Worker liveness against the captured press-clock instant."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.clock import resolve_now

WORKER_ALIVE_WITHIN = timedelta(seconds=60)


async def worker_is_alive(session: AsyncSession, *, now: datetime | None = None) -> bool:
    """Whether a worker has beaten recently at the captured instant.

    Used to decide whether waiting on the worker can possibly pay off.
    """
    row = await session.execute(
        text("SELECT EXISTS (SELECT 1 FROM worker_heartbeat WHERE last_beat_at > :since)"),
        {"since": resolve_now(now) - WORKER_ALIVE_WITHIN},
    )
    return bool(row.scalar_one())
