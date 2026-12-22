"""User-scoped Core persistence; the caller owns the transaction."""

from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.notebook_prefs import NotebookPrefs
from app.models import notebook_prefs as table
from app.repositories.base import BaseRepository


class NotebookPrefsReadRepository(BaseRepository):
    async def get(self, *, lock: bool = False) -> NotebookPrefs | None:
        statement = select(table).where(table.c.user_id == self.user_id)
        if lock:
            statement = statement.with_for_update()
        result = await self.session.execute(statement)
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return NotebookPrefs(**{key: row[key] for key in asdict(NotebookPrefs())})


class NotebookPrefsWriteRepository(NotebookPrefsReadRepository):
    async def create_if_absent(self, prefs: NotebookPrefs) -> bool:
        values = asdict(prefs)
        statement = (
            insert(table)
            .values(user_id=self.user_id, **values)
            .on_conflict_do_nothing(index_elements=[table.c.user_id])
            .returning(table.c.user_id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None

    async def save(self, prefs: NotebookPrefs) -> NotebookPrefs:
        values = asdict(prefs)
        statement = (
            insert(table)
            .values(user_id=self.user_id, **values)
            .on_conflict_do_update(
                index_elements=[table.c.user_id],
                set_=values,
                where=table.c.user_id == self.user_id,
            )
        )
        await self.session.execute(statement)
        saved = await self.get(lock=True)
        if saved is None:
            raise RuntimeError("Notebook preferences disappeared during save")
        return saved
