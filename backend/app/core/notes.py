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
class Kept:
    """The material one note keeps: mark ids and article ids, in the order kept.

    Ids, not joined content. A route that renders a note's sources reads the
    articles themselves, and that join belongs to the endpoint that needs it.
    """

    marks: list[uuid.UUID]
    sources: list[uuid.UUID]
