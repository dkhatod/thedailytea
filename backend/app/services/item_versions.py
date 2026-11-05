"""Saved source inspection; no remote fetch and no writes (ADR-0027)."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.item_versions import ItemVersion
from app.repositories.item_versions import ItemVersionRead


async def get_version(
    session: AsyncSession, *, user_id: uuid.UUID, version_id: uuid.UUID
) -> ItemVersion:
    return await ItemVersionRead(session, user_id=user_id).get(version_id)


async def latest_version(
    session: AsyncSession, *, user_id: uuid.UUID, item_id: uuid.UUID
) -> ItemVersion:
    return await ItemVersionRead(session, user_id=user_id).latest_for_item(item_id)
