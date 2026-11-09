"""Account weather preferences contract and isolation."""

import httpx
import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.weather_prefs import weather_prefs
from tests import test_reader_prefs as reader_tests

_reader = reader_tests._reader
client = reader_tests.client
database = reader_tests.database

pytestmark = pytest.mark.slow
URL = "/v1/me/weather"
DEFAULTS = {"location": None, "unit": "F", "mode": "manual"}
LOCATION = {"version": 1, "label": "Blacksburg", "latitude": 37.22957, "longitude": -80.41394}
ROUNDED = {**LOCATION, "latitude": 37.23, "longitude": -80.41}


async def test_roundtrip_clear_and_isolation(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await _reader(client, session)
    first_cookie = client.cookies.get("tdt_session")
    assert first_cookie is not None
    response = await client.get(URL)
    assert response.json() == {"saved": False, "preferences": DEFAULTS}
    assert response.headers["cache-control"] == "private, no-store"
    assert (
        await session.execute(select(weather_prefs).where(weather_prefs.c.user_id == user))
    ).first() is None
    response = await client.put(URL, json={"location": LOCATION, "unit": "C"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    assert response.json() == {
        "saved": True,
        "preferences": {"location": ROUNDED, "unit": "C", "mode": "manual"},
    }
    response = await client.put(URL, json={"location": LOCATION, "unit": "C", "mode": "device"})
    assert response.json() == {
        "saved": True,
        "preferences": {"location": ROUNDED, "unit": "C", "mode": "device"},
    }
    assert (await client.get(URL)).json() == response.json()
    row = (
        (await session.execute(select(weather_prefs).where(weather_prefs.c.user_id == user)))
        .mappings()
        .one()
    )
    assert float(row["latitude"]) == ROUNDED["latitude"]
    assert float(row["longitude"]) == ROUNDED["longitude"]
    client.cookies.clear()
    await _reader(client, session)
    assert (await client.get(URL)).json() == {"saved": False, "preferences": DEFAULTS}
    assert (await client.put(URL, json=DEFAULTS)).json() == {"saved": True, "preferences": DEFAULTS}
    client.cookies.clear()
    client.cookies.set("tdt_session", first_cookie)
    assert (await client.get(URL)).json()["preferences"] == {
        "location": ROUNDED,
        "unit": "C",
        "mode": "device",
    }
    legacy = await client.put(URL, json={"location": LOCATION, "unit": "C"})
    assert legacy.json()["preferences"]["mode"] == "manual"
    assert (await client.put(URL, json={"location": None, "unit": "C"})).json() == {
        "saved": True,
        "preferences": {"location": None, "unit": "C", "mode": "manual"},
    }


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
    assert (await client.put(URL, json=payload)).status_code == 422


async def test_auth_and_origin(client: httpx.AsyncClient, session: AsyncSession) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.put(URL, json=DEFAULTS)).status_code == 401
    await _reader(client, session)
    assert (
        await client.put(URL, json=DEFAULTS, headers={"Origin": "https://evil.example"})
    ).status_code == 403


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
    assert (await client.put(URL, json=DEFAULTS)).status_code == 200
    await session.execute(text("DELETE FROM users WHERE id=:u"), {"u": user})
    await session.commit()
    assert (
        await session.execute(select(weather_prefs).where(weather_prefs.c.user_id == user))
    ).first() is None
