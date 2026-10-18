"""Reading and saving a reader's settings (ADR-0014).

The one door the routes use, so `app.api` never touches `app.repositories`
(import-linter: "Entry points do not touch repositories or models"). Neither
function commits: the caller owns the transaction.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reader_prefs import ReaderPrefs
from app.repositories.reader import ReaderPrefsRepository


async def read_prefs(session: AsyncSession, *, user_id: uuid.UUID) -> ReaderPrefs:
    """The reader's settings, or the defaults when they have never saved any."""
    return await ReaderPrefsRepository(session, user_id=user_id).get()


async def save_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: ReaderPrefs
) -> ReaderPrefs:
    """Replace the reader's settings. One row per user, so this cannot duplicate."""
    return await ReaderPrefsRepository(session, user_id=user_id).save(prefs)
