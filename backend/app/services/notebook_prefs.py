"""Notebook account preferences, without transaction ownership."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.notebook_prefs import DEFAULT_PREFS, NotebookPrefs
from app.repositories.notebook_prefs import (
    NotebookPrefsReadRepository,
    NotebookPrefsWriteRepository,
)


async def read_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, lock: bool = False
) -> tuple[bool, NotebookPrefs]:
    prefs = await NotebookPrefsReadRepository(session, user_id=user_id).get(lock=lock)
    return prefs is not None, prefs if prefs is not None else DEFAULT_PREFS


async def create_prefs_if_absent(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: NotebookPrefs
) -> bool:
    return await NotebookPrefsWriteRepository(session, user_id=user_id).create_if_absent(prefs)


async def save_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: NotebookPrefs
) -> NotebookPrefs:
    return await NotebookPrefsWriteRepository(session, user_id=user_id).save(prefs)
