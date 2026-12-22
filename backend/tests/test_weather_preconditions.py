"""Weather preference ETag preconditions, isolation and concurrency."""

import asyncio

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import weather_prefs
from tests import test_reader_prefs as reader_tests

_reader = reader_tests._reader
client = reader_tests.client

pytestmark = pytest.mark.slow
URL = "/v1/account/weather"
DEFAULTS = {"location": None, "unit": "F", "mode": "manual"}
LOCATION = {"version": 1, "label": "Blacksburg", "latitude": 37.22957, "longitude": -80.41394}
ROUNDED = {**LOCATION, "latitude": 37.23, "longitude": -80.41}


async def _read(client: httpx.AsyncClient) -> tuple[dict, str]:
    response = await client.get(URL)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    return response.json(), response.headers["etag"]


async def _create(
    client: httpx.AsyncClient, payload: dict, headers: dict | None = None
) -> httpx.Response:
    return await client.put(URL, json=payload, headers={**(headers or {}), "If-None-Match": "*"})


async def test_roundtrip_clear_and_isolation(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await _reader(client, session)
    first_cookie = client.cookies.get("tdt_session")
    assert first_cookie is not None
    body, etag = await _read(client)
    assert body == {"user_id": str(user), "saved": False, "preferences": DEFAULTS}
    assert etag.startswith('"') and etag.endswith('"')
    assert etag != first_cookie
    assert (
        await session.execute(select(weather_prefs).where(weather_prefs.c.user_id == user))
    ).first() is None
    response = await _create(client, {"location": LOCATION, "unit": "C"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    created_etag = response.headers["etag"]
    assert created_etag != etag
    assert response.json() == {
        "user_id": str(user),
        "saved": True,
        "preferences": {"location": ROUNDED, "unit": "C", "mode": "manual"},
    }
    response = await client.put(
        URL,
        json={"location": LOCATION, "unit": "C", "mode": "device"},
        headers={"If-Match": created_etag},
    )
    assert response.status_code == 200
    assert response.json() == {
        "user_id": str(user),
        "saved": True,
        "preferences": {"location": ROUNDED, "unit": "C", "mode": "device"},
    }
    saved_etag = response.headers["etag"]
    assert saved_etag != created_etag
    assert (await _read(client))[0] == response.json()
    row = (
        (await session.execute(select(weather_prefs).where(weather_prefs.c.user_id == user)))
        .mappings()
        .one()
    )
    assert float(row["latitude"]) == ROUNDED["latitude"]
    assert float(row["longitude"]) == ROUNDED["longitude"]
    client.cookies.clear()
    other = await _reader(client, session)
    other_read, other_etag = await _read(client)
    assert other_read == {"user_id": str(other), "saved": False, "preferences": DEFAULTS}
    assert other_etag != saved_etag
    rejected = await client.put(
        URL, json={"location": LOCATION, "unit": "C"}, headers={"If-Match": saved_etag}
    )
    assert rejected.status_code == 412
    assert rejected.json()["code"] == "precondition_failed"
    assert rejected.headers["cache-control"] == "private, no-store"
    assert "Blacksburg" not in rejected.text
    assert (await _read(client))[0]["preferences"] == DEFAULTS
    assert (await _create(client, DEFAULTS)).json()["preferences"] == DEFAULTS
    client.cookies.clear()
    client.cookies.set("tdt_session", first_cookie)
    assert (await _read(client))[0]["preferences"] == {
        "location": ROUNDED,
        "unit": "C",
        "mode": "device",
    }
    legacy = await client.put(
        URL, json={"location": LOCATION, "unit": "C"}, headers={"If-Match": saved_etag}
    )
    assert legacy.json()["preferences"]["mode"] == "manual"
    cleared = await client.put(
        URL,
        json={"location": None, "unit": "C"},
        headers={"If-Match": legacy.headers["etag"]},
    )
    assert cleared.json()["preferences"] == {"location": None, "unit": "C", "mode": "manual"}


async def test_auth_origin_and_preconditions(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.put(URL, json=DEFAULTS)).status_code == 401
    await _reader(client, session)
    missing = await client.put(URL, json=DEFAULTS)
    assert missing.status_code == 412
    assert missing.json()["code"] == "precondition_failed"
    assert (
        await client.put(
            URL,
            json=DEFAULTS,
            headers={"If-None-Match": "*", "Origin": "https://evil.example"},
        )
    ).status_code == 403
    assert (
        await client.put(URL, json=DEFAULTS, headers={"If-None-Match": '"version"'})
    ).status_code == 422
    assert (await _create(client, DEFAULTS)).status_code == 200
    already = await _create(client, DEFAULTS)
    assert already.status_code == 412
    assert already.json()["code"] == "precondition_failed"


async def test_concurrent_create_and_same_etag_replace(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    creates = await asyncio.gather(
        _create(client, {"location": LOCATION, "unit": "C"}),
        _create(client, DEFAULTS),
    )
    assert sorted(response.status_code for response in creates) == [200, 412]
    winner = next(response for response in creates if response.status_code == 200)
    assert (await _read(client))[0] == winner.json()
    _, etag = await _read(client)
    headers = {"If-Match": etag}
    writes = await asyncio.gather(
        client.put(URL, json={"location": None, "unit": "C"}, headers=headers),
        client.put(URL, json={"location": LOCATION, "unit": "F"}, headers=headers),
    )
    assert sorted(response.status_code for response in writes) == [200, 412]
    winner = next(response for response in writes if response.status_code == 200)
    assert (await _read(client))[0] == winner.json()
