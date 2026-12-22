"""Reader-row locks that serialize act writes with their clearings."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_SHARE = text("SELECT id FROM users WHERE id = :user_id FOR SHARE")
_EXCLUSIVE = text("SELECT id FROM users WHERE id = :user_id FOR UPDATE")


async def lock_reader_shared(session: AsyncSession, *, user_id: uuid.UUID) -> None:
    """Hold the reader row shared until commit, so no clearing commits mid-act."""
    await session.execute(_SHARE, {"user_id": user_id})


async def lock_reader_exclusive(session: AsyncSession, *, user_id: uuid.UUID) -> None:
    """Hold the reader row exclusively until commit, so no act commits during a clearing."""
    await session.execute(_EXCLUSIVE, {"user_id": user_id})
