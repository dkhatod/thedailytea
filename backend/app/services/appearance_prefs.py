"""Account appearance preferences, without transaction ownership."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.appearance_prefs import DEFAULT_PREFS, AppearancePrefs
from app.repositories.appearance_prefs import (
    AppearancePrefsReadRepository,
    AppearancePrefsWriteRepository,
)


async def read_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, lock: bool = False
) -> tuple[bool, AppearancePrefs]:
    prefs = await AppearancePrefsReadRepository(session, user_id=user_id).get(lock=lock)
    return prefs is not None, prefs if prefs is not None else DEFAULT_PREFS


async def create_prefs_if_absent(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: AppearancePrefs
) -> bool:
    return await AppearancePrefsWriteRepository(session, user_id=user_id).create_if_absent(prefs)


async def save_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: AppearancePrefs
) -> AppearancePrefs:
    return await AppearancePrefsWriteRepository(session, user_id=user_id).save(prefs)
