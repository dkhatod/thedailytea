"""A source's two names: what it states, and the reader's alias (ADR-0095 §3).

`SourceRepository` is at its size budget, and names are one responsibility of
their own: they are read and written by surfaces that never touch a source's
config, health or links. This module holds that responsibility, scoped per
user exactly as `base.BaseRepository` requires.

`sources.name` is deliberately absent: it is the internal locator, it is never
printed (ADR-0095 §3), and nothing here may return it as a name.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text

from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError

#: `sources_display_alias_len` uses the same number; the CHECK is the backstop,
#: this constant is what the API's 422 is written against.
DISPLAY_ALIAS_MAX = 60


@dataclass(frozen=True)
class SourceNameParts:
    """The naming facts a resolver needs from the source row, and nothing else."""

    stated_name: str | None
    display_alias: str | None


class SourceNameRepository(BaseRepository):
    async def get_name_parts(self, source_id: uuid.UUID) -> SourceNameParts:
        """The stated name and the reader's alias; another user's source is not found."""
        row = await self.session.execute(
            text(
                "SELECT stated_name, display_alias FROM sources"
                " WHERE id = :id AND user_id = :user_id"
            ),
            {"id": source_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("source")
        return SourceNameParts(record["stated_name"], record["display_alias"])

    async def set_stated_name(self, *, source_id: uuid.UUID, stated_name: str | None) -> bool:
        """Store the name the publisher states. A blank name writes nothing.

        The host lifts the first non-empty `payload.source_name` of a successful
        run, so a run that states nothing must leave the last stated name alone
        (ADR-0095 §7). Returns whether a value was written.
        """
        name = (stated_name or "").strip()
        if not name:
            return False
        result = await self.session.execute(
            text("UPDATE sources SET stated_name = :name WHERE id = :id AND user_id = :user_id"),
            {"name": name, "id": source_id, "user_id": self.user_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("source")
        return True

    async def set_display_alias(self, *, source_id: uuid.UUID, name: str | None) -> None:
        """Set the reader's name for the source, or reset it with `None`.

        A blank or over-long name is refused here as a `ValueError`; the API
        turns that into 422 and the column's CHECK is the last line of defence.
        """
        if name is not None:
            name = name.strip()
            if not name:
                raise ValueError("a display alias cannot be empty")
            if len(name) > DISPLAY_ALIAS_MAX:
                raise ValueError(f"a display alias is at most {DISPLAY_ALIAS_MAX} characters")
        result = await self.session.execute(
            text("UPDATE sources SET display_alias = :name WHERE id = :id AND user_id = :user_id"),
            {"name": name, "id": source_id, "user_id": self.user_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("source")
