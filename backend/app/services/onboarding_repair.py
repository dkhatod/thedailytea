"""Bring an unconfigured pre-onboarding paper onto the default schedule."""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.papers import DEFAULT_PAPER_NAME, default_schedule
from app.core.schedule import compute_next_compose_at


async def restore_default_paper_schedule(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    timezone: str,
    now: datetime,
) -> None:
    schedule = default_schedule(timezone)
    await session.execute(
        text(
            "UPDATE profiles SET name = :name, schedule = CAST(:schedule AS jsonb),"
            " next_compose_at = :next WHERE id = :p AND user_id = :u"
        ),
        {
            "name": DEFAULT_PAPER_NAME,
            "schedule": json.dumps(schedule),
            "next": compute_next_compose_at(schedule, now),
            "p": profile_id,
            "u": user_id,
        },
    )
