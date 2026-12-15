"""Reading and writing a reader's notes (ADR-0025, docs/data-model.md §9).

The only door the routes use. None of these commit: the caller owns the
transaction, so a note and the material it keeps are written together or not at
all.

`edit` takes three optional fields because a rename and a body change arrive the
same way. `None` means "leave it alone", which is what the repository's
`COALESCE` does with it.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.notes import Kept, Note, NoteTextError
from app.core.nul import has_nul
from app.repositories.notes import NoteRepository


def _reject_nul(*pairs: tuple[str, object]) -> None:
    for field, value in pairs:
        if value is not None and has_nul(value):
            raise NoteTextError(field)


async def list_notes(session: AsyncSession, *, user_id: uuid.UUID) -> list[Note]:
    return await NoteRepository(session, user_id=user_id).list_notes()


async def get_note(session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID) -> Note:
    return await NoteRepository(session, user_id=user_id).get(note_id)


async def create_note(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    title: str,
    body: str = "",
    properties: list[dict[str, Any]] | None = None,
) -> Note:
    _reject_nul(("title", title), ("body", body), ("properties", properties))
    return await NoteRepository(session, user_id=user_id).create(
        title=title, body=body, properties=properties or []
    )


async def edit_note(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    note_id: uuid.UUID,
    title: str | None = None,
    body: str | None = None,
    properties: list[dict[str, Any]] | None = None,
) -> Note:
    _reject_nul(("title", title), ("body", body), ("properties", properties))
    return await NoteRepository(session, user_id=user_id).edit(
        note_id, title=title, body=body, properties=properties
    )


async def delete_note(session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID) -> None:
    await NoteRepository(session, user_id=user_id).delete(note_id)


async def kept_material(session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID) -> Kept:
    """What this note keeps, read as a whole so a caller cannot see half of it."""
    repository = NoteRepository(session, user_id=user_id)
    return Kept(
        marks=await repository.kept_marks(note_id),
        sources=await repository.kept_sources(note_id),
        aside=await repository.aside_marks(note_id),
    )


async def keep_mark(
    session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID, highlight_id: uuid.UUID
) -> None:
    await NoteRepository(session, user_id=user_id).keep_mark(note_id, highlight_id)


async def unkeep_mark(
    session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID, highlight_id: uuid.UUID
) -> None:
    await NoteRepository(session, user_id=user_id).unkeep_mark(note_id, highlight_id)


async def set_aside(
    session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID, highlight_id: uuid.UUID
) -> None:
    await NoteRepository(session, user_id=user_id).set_aside(note_id, highlight_id)


async def clear_aside(
    session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID, highlight_id: uuid.UUID
) -> None:
    await NoteRepository(session, user_id=user_id).clear_aside(note_id, highlight_id)


async def keep_source(
    session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID, item_id: uuid.UUID
) -> None:
    await NoteRepository(session, user_id=user_id).keep_source(note_id, item_id)


async def unkeep_source(
    session: AsyncSession, *, user_id: uuid.UUID, note_id: uuid.UUID, item_id: uuid.UUID
) -> None:
    await NoteRepository(session, user_id=user_id).unkeep_source(note_id, item_id)
