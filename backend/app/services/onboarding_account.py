"""The locked account row onboarding reads before preparing a paper."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession


async def lock_account(session: AsyncSession, user_id: uuid.UUID) -> RowMapping:
    user = await session.execute(
        text("SELECT timezone, onboarded_at FROM users WHERE id = :u FOR UPDATE"),
        {"u": user_id},
    )
    account = user.mappings().first()
    if account is None:
        raise ValueError("user not found")
    return account
