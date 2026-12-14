"""A notebook note, and the material it keeps (ADR-0025, docs/data-model.md §9).

A note is identified by its `id`, never its title. The title is a label the
reader may change: a wiki link resolves by id and renders the current title, so a
rename rewrites what a reader sees without breaking what points at it.

Titles are unique per reader, and a duplicate is refused at write time with a 409
rather than resolved at read time. A link that guesses is a link that points at a
note the reader did not mean.

Nothing here commits: the service owns the transaction, so one note and its
relationships are written together or not at all.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.errors import AppError

#: A title is one line a reader recognises in a list, not a document.
TITLE_MAX = 200


class NoteTextError(AppError):
    """A title, body or property carries a NUL byte Postgres cannot store.

    The title's whitespace squeeze does not remove a NUL (it is not
    whitespace), the body is free text, and `properties` is stored as
    jsonb — so each is refused at the service door with the field named
    in the detail, never the value.
    """

    code = "invalid_note"
    http_status = 422

    def __init__(self, field: str) -> None:
        super().__init__(f"a note {field} cannot contain a NUL byte")


class NoteTitleTaken(AppError):
    """This reader already has a note with this title (`notes_user_id_title_key`).

    Deliberately not hidden, unlike another reader's row: the collision is the
    reader's own, and naming it is the only way to resolve it.
    """

    code = "title_taken"
    http_status = 409


@dataclass(frozen=True)
class Note:
    """One note, as a value. `properties` is the reader's typed list, as stored."""

    id: uuid.UUID
    title: str
    body: str
    properties: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class KeptMark:
    """A mark a note keeps, with the little the notebook draws it from.

    The quote travels with the id, so the notebook shows what the reader kept and
    not a placeholder, and `block_index` is what jumping back to it needs.
    """

    highlight_id: uuid.UUID
    item_version_id: uuid.UUID
    block_index: int
    quote: str
    colour: str
    item_title: str | None
    item_url: str | None
    #: The source's name at capture time, snapshotted with the mark (slice E11).
    source_name: str | None = None


@dataclass(frozen=True)
class KeptSource:
    """An article a note works from: enough to name it and open it."""

    item_id: uuid.UUID
    item_title: str | None
    item_url: str | None


@dataclass(frozen=True)
class Kept:
    """The material one note keeps, in the order the reader kept it."""

    marks: list[KeptMark]
    sources: list[KeptSource]
    #: Highlights this reader set aside for this note. Ids only: the notebook
    #: already holds the mark it hides, so a copy of the quote would be dead weight.
    aside: list[uuid.UUID]
