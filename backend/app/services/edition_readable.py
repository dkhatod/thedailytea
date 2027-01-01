"""Which stored editions the reader can render today (ADR-0088 am.38).

One owner for the readability rule: another reader's row, an edition written by a retired
composer and an unknown id all answer False, so every read collapses to the same plain 404
(`docs/auth-and-api.md` §3).
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def readable_edition(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> bool:
    found = await session.scalar(
        text("SELECT 1 FROM editions WHERE id = :id AND user_id = :u"),
        {"id": edition_id, "u": user_id},
    )
    return found is not None
