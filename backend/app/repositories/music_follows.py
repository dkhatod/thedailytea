from __future__ import annotations

from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.music_follows import MusicFollow, MusicFollows
from app.models import music_follows as table
from app.repositories.base import BaseRepository


class MusicFollowsReadRepository(BaseRepository):
    async def get(self) -> MusicFollows | None:
        result = await self.session.execute(select(table).where(table.c.user_id == self.user_id))
        row = result.mappings().one_or_none()
        if row is None:
            return None
        artists = tuple(
            MusicFollow(
                mbid=entry["mbid"],
                name=entry["name"],
                disambiguation=entry.get("disambiguation", ""),
                added_via=entry["added_via"],
                added_at=entry["added_at"],
            )
            for entry in row["artists"]
        )
        return MusicFollows(schema=row["schema_version"], artists=artists)


class MusicFollowsWriteRepository(MusicFollowsReadRepository):
    async def save(self, follows: MusicFollows) -> MusicFollows:
        values = {
            "schema_version": follows.schema,
            "artists": [asdict(row) for row in follows.artists],
        }
        statement = insert(table).values(user_id=self.user_id, **values)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.user_id],
            set_=values,
            where=table.c.user_id == self.user_id,
        )
        await self.session.execute(statement)
        saved = await self.get()
        if saved is None:
            raise RuntimeError("music follows disappeared during save")
        return saved
