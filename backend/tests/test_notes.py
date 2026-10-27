"""Notes and the material they keep (ADR-0025, docs/data-model.md §9).

**Written against the contract before the routes exist** (TDD). Marked `slow`:
the scoping invariants and the unique title only hold against real Postgres.

Contract under test:

- A note is identified by its `id`. Two notes by one reader cannot share a title,
  and the collision is a 409 rather than a silent second row.
- A title is one non-blank line; whitespace collapses and `"   "` is refused.
- Scoping: another reader's note is absent from a list and not-found on get, edit
  and delete. It never says "exists but forbidden".
- An edit that omits a field leaves it alone.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.notes import NoteTitleTaken
from app.repositories.errors import NotFoundError
from app.schemas.notes import NoteCreate, NotePatch
from app.services import notes as note_service
from tests.support import make_user

pytestmark = pytest.mark.slow


@pytest.fixture()
async def reader(session: AsyncSession, cleanup: list[uuid.UUID]) -> uuid.UUID:
    user_id = await make_user(session)
    cleanup.append(user_id)
    return user_id


async def test_a_note_round_trips(session: AsyncSession, reader: uuid.UUID) -> None:
    created = await note_service.create_note(
        session,
        user_id=reader,
        title="Attention needs an ending",
        body="An ending gives an experience a shape.",
        properties=[{"name": "Themes", "type": "list", "value": "attention,design"}],
    )

    assert created.title == "Attention needs an ending"
    assert created.properties[0]["name"] == "Themes"

    fetched = await note_service.get_note(session, user_id=reader, note_id=created.id)
    assert fetched.body.startswith("An ending gives")

    listed = await note_service.list_notes(session, user_id=reader)
    assert [note.id for note in listed] == [created.id]


async def test_a_title_is_one_non_blank_line() -> None:
    assert NoteCreate(title="  A   stopping \n point ").title == "A stopping point"
    assert NotePatch(title="  Walking  ").title == "Walking"
    # Omitting a field is not the same as clearing it.
    assert NotePatch().title is None


@pytest.mark.parametrize("blank", ["", "   ", "\n\t "])
def test_a_note_needs_a_title(blank: str) -> None:
    with pytest.raises(ValidationError):
        NoteCreate(title=blank)


async def test_two_notes_cannot_share_a_title(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    first = await note_service.create_note(session, user_id=reader, title="A stopping point")

    with pytest.raises(NoteTitleTaken):
        await note_service.create_note(session, user_id=reader, title="A stopping point")

    other = await note_service.create_note(session, user_id=reader, title="Walking")
    with pytest.raises(NoteTitleTaken):
        await note_service.edit_note(
            session, user_id=reader, note_id=other.id, title="A stopping point"
        )

    # The refused rename left the note alone, and the transaction still works.
    unchanged = await note_service.get_note(session, user_id=reader, note_id=other.id)
    assert unchanged.title == "Walking"
    assert first.title == "A stopping point"


async def test_another_reader_cannot_see_or_touch_a_note(
    session: AsyncSession, reader: uuid.UUID, cleanup: list[uuid.UUID]
) -> None:
    stranger = await make_user(session)
    cleanup.append(stranger)
    mine = await note_service.create_note(session, user_id=reader, title="Mine")

    assert await note_service.list_notes(session, user_id=stranger) == []
    with pytest.raises(NotFoundError):
        await note_service.get_note(session, user_id=stranger, note_id=mine.id)
    with pytest.raises(NotFoundError):
        await note_service.edit_note(
            session, user_id=stranger, note_id=mine.id, title="Stolen"
        )
    with pytest.raises(NotFoundError):
        await note_service.delete_note(session, user_id=stranger, note_id=mine.id)

    # Still the reader's, and unchanged.
    assert (await note_service.get_note(session, user_id=reader, note_id=mine.id)).title == "Mine"


async def test_an_edit_keeps_what_was_not_given(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    properties: list[dict[str, Any]] = [{"name": "Themes", "type": "list", "value": "attention"}]
    note = await note_service.create_note(
        session, user_id=reader, title="Friction", body="First.", properties=properties
    )

    edited = await note_service.edit_note(
        session, user_id=reader, note_id=note.id, body="Second."
    )

    assert edited.title == "Friction"
    assert edited.body == "Second."
    assert edited.properties == properties


async def test_deleting_a_note_removes_it(session: AsyncSession, reader: uuid.UUID) -> None:
    note = await note_service.create_note(session, user_id=reader, title="Temporary")

    await note_service.delete_note(session, user_id=reader, note_id=note.id)

    assert await note_service.list_notes(session, user_id=reader) == []
    with pytest.raises(NotFoundError):
        await note_service.delete_note(session, user_id=reader, note_id=note.id)
