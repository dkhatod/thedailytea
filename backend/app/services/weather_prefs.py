"""Account weather preferences, without transaction ownership."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.weather_prefs import DEFAULT_PREFS, WeatherPrefs
from app.repositories.weather_prefs import WeatherPrefsReadRepository, WeatherPrefsWriteRepository


class InvalidWeatherPrefsError(AppError):
    """A saved preference carries a NUL byte Postgres text cannot store."""

    code = "invalid_weather_prefs"
    http_status = 422

    def __init__(self) -> None:
        super().__init__("a weather location label cannot contain a NUL byte")


async def read_prefs(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[bool, WeatherPrefs]:
    prefs = await WeatherPrefsReadRepository(session, user_id=user_id).get()
    return prefs is not None, prefs if prefs is not None else DEFAULT_PREFS


async def save_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: WeatherPrefs
) -> WeatherPrefs:
    # The label is a free-text column; a NUL in it would reach the insert
    # as a 500 instead of this refusal.
    if prefs.location is not None and "\x00" in prefs.location.label:
        raise InvalidWeatherPrefsError()
    return await WeatherPrefsWriteRepository(session, user_id=user_id).save(prefs)
