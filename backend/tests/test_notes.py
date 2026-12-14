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
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.notes import NoteTitleTaken
from app.repositories.errors import NotFoundError
from app.schemas.notes import NoteCreate, NotePatch
from app.services import notes as note_service
from tests.compose_fixtures import seed_item, seed_source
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


async def test_two_notes_cannot_share_a_title(session: AsyncSession, reader: uuid.UUID) -> None:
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
        await note_service.edit_note(session, user_id=stranger, note_id=mine.id, title="Stolen")
    with pytest.raises(NotFoundError):
        await note_service.delete_note(session, user_id=stranger, note_id=mine.id)

    # Still the reader's, and unchanged.
    assert (await note_service.get_note(session, user_id=reader, note_id=mine.id)).title == "Mine"


async def test_an_edit_keeps_what_was_not_given(session: AsyncSession, reader: uuid.UUID) -> None:
    properties: list[dict[str, Any]] = [{"name": "Themes", "type": "list", "value": "attention"}]
    note = await note_service.create_note(
        session, user_id=reader, title="Friction", body="First.", properties=properties
    )

    edited = await note_service.edit_note(session, user_id=reader, note_id=note.id, body="Second.")

    assert edited.title == "Friction"
    assert edited.body == "Second."
    assert edited.properties == properties


async def test_deleting_a_note_removes_it(session: AsyncSession, reader: uuid.UUID) -> None:
    note = await note_service.create_note(session, user_id=reader, title="Temporary")

    await note_service.delete_note(session, user_id=reader, note_id=note.id)

    assert await note_service.list_notes(session, user_id=reader) == []
    with pytest.raises(NotFoundError):
        await note_service.delete_note(session, user_id=reader, note_id=note.id)


# --- the material a note keeps ----------------------------------------------


async def _seed_material(session: AsyncSession, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    """One source, one article and one version, owned by `user_id`.

    Returns `(item_id, item_version_id)`.
    """
    source_id = await seed_source(session, user_id=user_id, alias=f"s{uuid.uuid4().hex[:8]}")
    return await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"e{uuid.uuid4().hex[:8]}",
        title="An article",
        url="https://example.com/an-article",
        published_at=None,
    )


async def _seed_mark(
    session: AsyncSession, *, user_id: uuid.UUID, item_version_id: uuid.UUID, start: int = 0
) -> uuid.UUID:
    """A mark on the words `[start, start + 11)` of a version."""
    row = await session.execute(
        text(
            "INSERT INTO item_highlights"
            " (user_id, item_version_id, block_index, start_offset, end_offset, quote, colour)"
            " VALUES (:u, :v, 0, :start, :end, 'Kept words', 'amber') RETURNING id"
        ),
        {"u": user_id, "v": item_version_id, "start": start, "end": start + 11},
    )
    return row.scalar_one()


async def test_a_note_keeps_a_mark_and_lets_it_go(session: AsyncSession, reader: uuid.UUID) -> None:
    _, version_id = await _seed_material(session, reader)
    mark_id = await _seed_mark(session, user_id=reader, item_version_id=version_id)
    note = await note_service.create_note(session, user_id=reader, title="Attention")

    await note_service.keep_mark(session, user_id=reader, note_id=note.id, highlight_id=mark_id)
    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    # The quote and the article travel with the keep: the notebook draws them, so
    # it does not have to ask twice.
    assert [mark.highlight_id for mark in kept.marks] == [mark_id]
    assert kept.marks[0].quote == "Kept words"
    assert kept.marks[0].colour == "amber"
    assert kept.marks[0].item_title == "An article"

    await note_service.unkeep_mark(session, user_id=reader, note_id=note.id, highlight_id=mark_id)
    assert (await note_service.kept_material(session, user_id=reader, note_id=note.id)).marks == []

    with pytest.raises(NotFoundError):
        await note_service.unkeep_mark(
            session, user_id=reader, note_id=note.id, highlight_id=mark_id
        )


async def test_keeping_the_same_mark_twice_is_one_keep(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    _, version_id = await _seed_material(session, reader)
    mark_id = await _seed_mark(session, user_id=reader, item_version_id=version_id)
    note = await note_service.create_note(session, user_id=reader, title="Pressing twice")

    for _ in range(2):
        await note_service.keep_mark(session, user_id=reader, note_id=note.id, highlight_id=mark_id)

    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    assert [mark.highlight_id for mark in kept.marks] == [mark_id]


async def test_kept_marks_follow_the_order_they_were_kept(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    _, version_id = await _seed_material(session, reader)
    first = await _seed_mark(session, user_id=reader, item_version_id=version_id, start=0)
    second = await _seed_mark(session, user_id=reader, item_version_id=version_id, start=20)
    note = await note_service.create_note(session, user_id=reader, title="In order")

    # Kept out of reading order on purpose: the note's order is the reader's.
    await note_service.keep_mark(session, user_id=reader, note_id=note.id, highlight_id=second)
    await note_service.keep_mark(session, user_id=reader, note_id=note.id, highlight_id=first)

    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    assert [mark.highlight_id for mark in kept.marks] == [second, first]


async def test_a_note_keeps_a_source(session: AsyncSession, reader: uuid.UUID) -> None:
    item_id, _ = await _seed_material(session, reader)
    note = await note_service.create_note(session, user_id=reader, title="The whole piece")

    await note_service.keep_source(session, user_id=reader, note_id=note.id, item_id=item_id)
    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    assert [source.item_id for source in kept.sources] == [item_id]
    # The article names itself, so the notebook can open it without a second call.
    assert kept.sources[0].item_title == "An article"

    await note_service.unkeep_source(session, user_id=reader, note_id=note.id, item_id=item_id)
    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    assert kept.sources == []


async def test_a_kept_source_cites_the_version_it_cited_not_the_latest(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    """Slice E14: keeping a source pins the exact version it cited; a
    later fetch appending a retitled version must not repoint the keep."""
    from app.repositories.pool import PoolRepository

    item_id, _version_id = await _seed_material(session, reader)
    note = await note_service.create_note(session, user_id=reader, title="Pinned citation")
    await note_service.keep_source(session, user_id=reader, note_id=note.id, item_id=item_id)

    await PoolRepository(session, user_id=reader).insert_version(
        item_id=item_id,
        type="article",
        schema_version=1,
        title="Retitled later",
        url="https://example.com/retitled",
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload={},
        content_hash=b"\x07" * 32,
        content_hash_version=1,
        fetched_at=datetime.now(UTC),
    )
    await session.commit()

    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    assert kept.sources[0].item_title == "An article"
    assert kept.sources[0].item_url == "https://example.com/an-article"


async def test_deleting_a_note_takes_its_kept_rows_with_it(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    item_id, version_id = await _seed_material(session, reader)
    mark_id = await _seed_mark(session, user_id=reader, item_version_id=version_id)
    note = await note_service.create_note(session, user_id=reader, title="Undoable")
    await note_service.keep_mark(session, user_id=reader, note_id=note.id, highlight_id=mark_id)
    await note_service.keep_source(session, user_id=reader, note_id=note.id, item_id=item_id)

    await note_service.delete_note(session, user_id=reader, note_id=note.id)

    for table in ("note_marks", "note_sources"):
        remaining = await session.execute(
            text(f"SELECT count(*) FROM {table} WHERE note_id = :n"),  # noqa: S608
            {"n": note.id},
        )
        assert remaining.scalar_one() == 0


async def test_deleting_a_highlight_leaves_no_dangling_pin(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    _, version_id = await _seed_material(session, reader)
    mark_id = await _seed_mark(session, user_id=reader, item_version_id=version_id)
    note = await note_service.create_note(session, user_id=reader, title="Unpinned")
    await note_service.keep_mark(session, user_id=reader, note_id=note.id, highlight_id=mark_id)

    await session.execute(text("DELETE FROM item_highlights WHERE id = :i"), {"i": mark_id})

    # The mark is gone, so the pin is gone: no row points at nothing.
    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    assert kept.marks == []
    # The note itself survives.
    survives = await note_service.get_note(session, user_id=reader, note_id=note.id)
    assert survives.title == "Unpinned"


async def test_material_that_is_not_this_readers_cannot_be_kept(
    session: AsyncSession, reader: uuid.UUID, cleanup: list[uuid.UUID]
) -> None:
    stranger = await make_user(session)
    cleanup.append(stranger)
    _, my_version = await _seed_material(session, reader)
    _, their_version = await _seed_material(session, stranger)
    my_mark = await _seed_mark(session, user_id=reader, item_version_id=my_version)
    their_mark = await _seed_mark(session, user_id=stranger, item_version_id=their_version)
    my_note = await note_service.create_note(session, user_id=reader, title="Mine")
    their_note = await note_service.create_note(session, user_id=stranger, title="Theirs")

    # Their mark may not enter my note...
    with pytest.raises(NotFoundError):
        await note_service.keep_mark(
            session, user_id=reader, note_id=my_note.id, highlight_id=their_mark
        )
    # ...and my mark may not enter their note.
    with pytest.raises(NotFoundError):
        await note_service.keep_mark(
            session, user_id=stranger, note_id=their_note.id, highlight_id=my_mark
        )

    # Nothing was written either way.
    kept = await note_service.kept_material(session, user_id=reader, note_id=my_note.id)
    assert kept.marks == []


async def test_kept_material_of_another_readers_note_is_not_found(
    session: AsyncSession, reader: uuid.UUID, cleanup: list[uuid.UUID]
) -> None:
    stranger = await make_user(session)
    cleanup.append(stranger)
    note = await note_service.create_note(session, user_id=reader, title="Private")

    # Not an empty list: an empty notebook and someone else's notebook must not
    # answer the same way.
    with pytest.raises(NotFoundError):
        await note_service.kept_material(session, user_id=stranger, note_id=note.id)


async def test_a_note_sets_a_comment_aside_and_brings_it_back(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    """Set-aside is per note, and it travels with the kept material."""
    _, version_id = await _seed_material(session, reader)
    mark_id = await _seed_mark(session, user_id=reader, item_version_id=version_id)
    note = await note_service.create_note(session, user_id=reader, title="Set aside")

    # Setting aside twice is one judgment, as keeping twice is one pin.
    for _ in range(2):
        await note_service.set_aside(session, user_id=reader, note_id=note.id, highlight_id=mark_id)
    kept = await note_service.kept_material(session, user_id=reader, note_id=note.id)
    assert kept.aside == [mark_id]
    # A set-aside comment is not a pin: the two judgments stay independent.
    assert kept.marks == []

    await note_service.clear_aside(session, user_id=reader, note_id=note.id, highlight_id=mark_id)
    assert (await note_service.kept_material(session, user_id=reader, note_id=note.id)).aside == []

    with pytest.raises(NotFoundError):
        await note_service.clear_aside(
            session, user_id=reader, note_id=note.id, highlight_id=mark_id
        )


async def test_set_aside_is_scoped_to_one_note(session: AsyncSession, reader: uuid.UUID) -> None:
    _, version_id = await _seed_material(session, reader)
    mark_id = await _seed_mark(session, user_id=reader, item_version_id=version_id)
    first = await note_service.create_note(session, user_id=reader, title="First")
    second = await note_service.create_note(session, user_id=reader, title="Second")

    await note_service.set_aside(session, user_id=reader, note_id=first.id, highlight_id=mark_id)

    assert (await note_service.kept_material(session, user_id=reader, note_id=first.id)).aside == [
        mark_id
    ]
    assert (
        await note_service.kept_material(session, user_id=reader, note_id=second.id)
    ).aside == []


async def test_another_readers_comment_cannot_be_set_aside_here(
    session: AsyncSession, reader: uuid.UUID, cleanup: list[uuid.UUID]
) -> None:
    stranger = await make_user(session)
    cleanup.append(stranger)
    _, _my_version = await _seed_material(session, reader)
    _, their_version = await _seed_material(session, stranger)
    their_mark = await _seed_mark(session, user_id=stranger, item_version_id=their_version)
    my_note = await note_service.create_note(session, user_id=reader, title="Mine aside")

    # The composite foreign key refuses it; the answer is the same 404 as a row
    # that does not exist.
    with pytest.raises(NotFoundError):
        await note_service.set_aside(
            session, user_id=reader, note_id=my_note.id, highlight_id=their_mark
        )
    assert (
        await note_service.kept_material(session, user_id=reader, note_id=my_note.id)
    ).aside == []


async def test_deleting_a_mark_takes_its_aside_rows_with_it(
    session: AsyncSession, reader: uuid.UUID
) -> None:
    """A deleted highlight must not leave a dangling set-aside row."""
    _, version_id = await _seed_material(session, reader)
    mark_id = await _seed_mark(session, user_id=reader, item_version_id=version_id)
    note = await note_service.create_note(session, user_id=reader, title="Dangling")
    await note_service.set_aside(session, user_id=reader, note_id=note.id, highlight_id=mark_id)

    await session.execute(
        text("DELETE FROM item_highlights WHERE id = :id AND user_id = :u"),
        {"id": mark_id, "u": reader},
    )

    # The note remains, and it no longer claims to hide a mark that is gone.
    assert (await note_service.kept_material(session, user_id=reader, note_id=note.id)).aside == []
