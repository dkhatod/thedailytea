"""Account weather preferences, without transaction ownership."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.weather_prefs import DEFAULT_PREFS, WeatherPrefs
from app.repositories.weather_prefs import WeatherPrefsReadRepository, WeatherPrefsWriteRepository


async def read_prefs(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[bool, WeatherPrefs]:
    prefs = await WeatherPrefsReadRepository(session, user_id=user_id).get()
    return prefs is not None, prefs if prefs is not None else DEFAULT_PREFS


async def save_prefs(
    session: AsyncSession, *, user_id: uuid.UUID, prefs: WeatherPrefs
) -> WeatherPrefs:
    return await WeatherPrefsWriteRepository(session, user_id=user_id).save(prefs)
