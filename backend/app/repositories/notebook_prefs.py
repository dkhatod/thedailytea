"""User-scoped Core persistence; the caller owns the transaction."""

from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.notebook_prefs import NotebookPrefs
from app.models import notebook_prefs as table
from app.repositories.base import BaseRepository


class NotebookPrefsReadRepository(BaseRepository):
    async def get(self) -> NotebookPrefs | None:
        result = await self.session.execute(select(table).where(table.c.user_id == self.user_id))
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return NotebookPrefs(**{key: row[key] for key in asdict(NotebookPrefs())})


class NotebookPrefsWriteRepository(NotebookPrefsReadRepository):
    async def save(self, prefs: NotebookPrefs) -> NotebookPrefs:
        values = asdict(prefs)
        statement = insert(table).values(user_id=self.user_id, **values)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.user_id],
            set_=values,
            where=table.c.user_id == self.user_id,
        )
        await self.session.execute(statement)
        saved = await self.get()
        if saved is None:
            raise RuntimeError("Notebook preferences disappeared during save")
        return saved
