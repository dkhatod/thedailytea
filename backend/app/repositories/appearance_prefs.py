"""User-scoped appearance persistence; the caller owns the transaction."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.appearance_prefs import AppearancePrefs
from app.models import appearance_prefs as table
from app.repositories.base import BaseRepository


class AppearancePrefsReadRepository(BaseRepository):
    async def get(self) -> AppearancePrefs | None:
        result = await self.session.execute(select(table).where(table.c.user_id == self.user_id))
        row = result.mappings().one_or_none()
        return AppearancePrefs(time_preference=row["time_preference"]) if row else None


class AppearancePrefsWriteRepository(AppearancePrefsReadRepository):
    async def save(self, prefs: AppearancePrefs) -> AppearancePrefs:
        values = {"time_preference": prefs.time_preference}
        statement = insert(table).values(user_id=self.user_id, **values)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.user_id], set_=values, where=table.c.user_id == self.user_id
        )
        await self.session.execute(statement)
        return prefs
