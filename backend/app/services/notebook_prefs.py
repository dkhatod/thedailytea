"""Notebook account preferences, without transaction ownership."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.notebook_prefs import DEFAULT_PREFS, NotebookPrefs
from app.repositories.notebook_prefs import (
    NotebookPrefsReadRepository,
    NotebookPrefsWriteRepository,
)


async def read_prefs(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[bool, NotebookPrefs]:
    prefs = await NotebookPrefsReadRepository(session, user_id=user_id).get()
    return prefs is not None, prefs if prefs is not None else DEFAULT_PREFS


async def save_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: NotebookPrefs, only_if_unset: bool = False
) -> NotebookPrefs:
    return await NotebookPrefsWriteRepository(session, user_id=user_id).save(
        prefs, only_if_unset=only_if_unset
    )
