"""Account weather preferences validation, constraints and cascade."""

import httpx
import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import weather_prefs
from tests import test_reader_prefs as reader_tests

_reader = reader_tests._reader
client = reader_tests.client

pytestmark = pytest.mark.slow
URL = "/v1/account/weather"
DEFAULTS = {"location": None, "unit": "F", "mode": "manual"}
LOCATION = {"version": 1, "label": "Blacksburg", "latitude": 37.22957, "longitude": -80.41394}


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"location": None},
        {"location": None, "unit": "K"},
        {"location": None, "unit": "F", "mode": "device"},
        {"location": LOCATION, "unit": "F", "mode": "automatic"},
        {"location": LOCATION, "unit": "F", "mode": None},
        {"location": None, "unit": "F", "extra": 1},
        {"location": {**LOCATION, "version": True}, "unit": "F"},
        {"location": {**LOCATION, "version": 2}, "unit": "F"},
        {"location": {**LOCATION, "label": ""}, "unit": "F"},
        {"location": {**LOCATION, "latitude": 91}, "unit": "F"},
        {"location": {**LOCATION, "longitude": -181}, "unit": "F"},
        {"location": {**LOCATION, "latitude": True}, "unit": "F"},
        {"location": {**LOCATION, "extra": 1}, "unit": "F"},
    ],
)
async def test_validation(client: httpx.AsyncClient, session: AsyncSession, payload: dict) -> None:
    await _reader(client, session)
    response = await client.put(URL, json=payload, headers={"If-None-Match": "*"})
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


@pytest.mark.parametrize(
    "values",
    [
        {"unit": "K"},
        {"unit": "F", "mode": "device"},
        {"unit": "F", "mode": "automatic"},
        {"unit": "F", "location_version": 1},
        {"unit": "F", "location_version": 1, "label": "x", "latitude": 91, "longitude": 0},
        {"unit": "F", "location_version": 2, "label": "x", "latitude": 0, "longitude": 0},
    ],
)
async def test_database_constraints(
    client: httpx.AsyncClient, session: AsyncSession, values: dict
) -> None:
    user = await _reader(client, session)
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(insert(weather_prefs).values(user_id=user, **values))


async def test_account_deletion_cascades(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await _reader(client, session)
    response = await client.put(URL, json=DEFAULTS, headers={"If-None-Match": "*"})
    assert response.status_code == 200
    await session.execute(text("DELETE FROM users WHERE id=:u"), {"u": user})
    await session.commit()
    assert (
        await session.execute(select(weather_prefs).where(weather_prefs.c.user_id == user))
    ).first() is None
