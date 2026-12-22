"""User-scoped weather preference persistence; caller owns the transaction."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.weather_prefs import WeatherLocation, WeatherPrefs
from app.models import weather_prefs as table
from app.repositories.base import BaseRepository


class WeatherPrefsReadRepository(BaseRepository):
    async def get(self, *, lock: bool = False) -> WeatherPrefs | None:
        statement = select(table).where(table.c.user_id == self.user_id)
        if lock:
            statement = statement.with_for_update()
        result = await self.session.execute(statement)
        row = result.mappings().one_or_none()
        if row is None:
            return None
        location = None
        if row["location_version"] is not None:
            location = WeatherLocation(
                version=row["location_version"],
                label=row["label"],
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
            )
        return WeatherPrefs(location=location, unit=row["unit"], mode=row["mode"])


class WeatherPrefsWriteRepository(WeatherPrefsReadRepository):
    async def create_if_absent(self, prefs: WeatherPrefs) -> bool:
        location = prefs.location
        values = {
            "location_version": location.version if location else None,
            "label": location.label if location else None,
            "latitude": location.latitude if location else None,
            "longitude": location.longitude if location else None,
            "unit": prefs.unit,
            "mode": prefs.mode,
        }
        statement = (
            insert(table)
            .values(user_id=self.user_id, **values)
            .on_conflict_do_nothing(index_elements=[table.c.user_id])
            .returning(table.c.user_id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None

    async def save(self, prefs: WeatherPrefs) -> WeatherPrefs:
        location = prefs.location
        values = {
            "location_version": location.version if location else None,
            "label": location.label if location else None,
            "latitude": location.latitude if location else None,
            "longitude": location.longitude if location else None,
            "unit": prefs.unit,
            "mode": prefs.mode,
        }
        statement = insert(table).values(user_id=self.user_id, **values)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.user_id], set_=values, where=table.c.user_id == self.user_id
        )
        await self.session.execute(statement)
        saved = await self.get(lock=True)
        if saved is None:
            raise RuntimeError("Weather preferences disappeared during save")
        return saved
