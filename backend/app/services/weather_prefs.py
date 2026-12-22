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


async def read_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, lock: bool = False
) -> tuple[bool, WeatherPrefs]:
    prefs = await WeatherPrefsReadRepository(session, user_id=user_id).get(lock=lock)
    return prefs is not None, prefs if prefs is not None else DEFAULT_PREFS


def _validate(prefs: WeatherPrefs) -> None:
    if prefs.location is not None and "\x00" in prefs.location.label:
        raise InvalidWeatherPrefsError()


async def create_prefs_if_absent(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: WeatherPrefs
) -> bool:
    _validate(prefs)
    return await WeatherPrefsWriteRepository(session, user_id=user_id).create_if_absent(prefs)


async def save_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: WeatherPrefs
) -> WeatherPrefs:
    _validate(prefs)
    return await WeatherPrefsWriteRepository(session, user_id=user_id).save(prefs)
