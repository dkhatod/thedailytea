"""Owned profile reads and proposed-number allocation for publication.

Every statement is scoped by user_id: a foreign paper is not found, never read or locked.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.editions import Profile


async def owner_for(session: AsyncSession, profile_id: uuid.UUID) -> uuid.UUID:
    """The owner of a paper for internal callers that were handed only its id."""
    found = await session.scalar(
        text("SELECT user_id FROM papers WHERE id = :p"),
        {"p": profile_id},
    )
    if found is None:
        raise KeyError(f"profile not found: {profile_id}")
    return uuid.UUID(str(found))


async def read_profile(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    lock: bool = False,
) -> Profile:
    statement = (
        "SELECT id, user_id, name, schedule FROM papers WHERE id = :p AND user_id = :u FOR UPDATE"
        if lock
        else "SELECT id, user_id, name, schedule FROM papers WHERE id = :p AND user_id = :u"
    )
    record = (
        (await session.execute(text(statement), {"p": profile_id, "u": user_id})).mappings().first()
    )
    if record is None:
        raise KeyError(f"profile not found: {profile_id}")
    return Profile(
        id=record["id"],
        user_id=record["user_id"],
        name=record["name"],
        schedule=record["schedule"],
    )


async def next_edition_number(
    session: AsyncSession, *, profile_id: uuid.UUID, user_id: uuid.UUID
) -> int:
    number = await session.scalar(
        text(
            "SELECT COALESCE(MAX(number), 0) + 1 FROM editions WHERE paper_id = :p AND user_id = :u"
        ),
        {"p": profile_id, "u": user_id},
    )
    return int(number)


async def source_configs(
    session: AsyncSession, *, user_id: uuid.UUID, source_ids: Sequence[uuid.UUID]
) -> Mapping[uuid.UUID, Mapping[str, object]]:
    if not source_ids:
        return {}
    rows = await session.execute(
        text("SELECT id, config FROM sources WHERE user_id = :u AND id = ANY(:ids)"),
        {"u": user_id, "ids": list(source_ids)},
    )
    return {
        row["id"]: row["config"] if isinstance(row["config"], Mapping) else {}
        for row in rows.mappings()
    }
