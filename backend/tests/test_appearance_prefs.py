"""Account appearance contract, isolation, and database constraints."""

import asyncio

import httpx2 as httpx
import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.appearance_prefs import appearance_prefs
from tests import test_reader_prefs as reader_tests

_reader = reader_tests._reader
client = reader_tests.client
# No `database` re-export: it would shadow the identical one in `conftest.py`.

pytestmark = pytest.mark.slow
URL = "/v1/me/appearance"
DEFAULTS = {"time_preference": "auto"}


async def _token(client: httpx.AsyncClient) -> str:
    response = await client.get(URL)
    assert response.status_code == 200
    return response.json()["write_token"]


async def _put(
    client: httpx.AsyncClient, payload: dict, headers: dict | None = None
) -> httpx.Response:
    return await client.put(
        URL, json=payload, headers={**(headers or {}), "X-Appearance-Token": await _token(client)}
    )


async def test_roundtrip_and_isolation(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await _reader(client, session)
    first_cookie = client.cookies.get("tdt_session")
    assert first_cookie is not None
    response = await client.get(URL)
    assert response.status_code == 200
    token = response.json()["write_token"]
    assert response.json() == {
        "user_id": str(user),
        "write_token": token,
        "saved": False,
        "preferences": DEFAULTS,
    }
    assert response.headers["cache-control"] == "private, no-store"
    assert (
        await session.execute(select(appearance_prefs).where(appearance_prefs.c.user_id == user))
    ).first() is None
    for value in ("day", "night", "auto"):
        response = await _put(client, {"time_preference": value})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "private, no-store"
        assert response.json() == {
            "user_id": str(user),
            "write_token": token,
            "saved": True,
            "preferences": {"time_preference": value},
        }
        assert (await client.get(URL)).json() == response.json()
    client.cookies.clear()
    second_user = await _reader(client, session)
    second_read = (await client.get(URL)).json()
    assert second_read == {
        "user_id": str(second_user),
        "write_token": second_read["write_token"],
        "saved": False,
        "preferences": DEFAULTS,
    }
    assert second_read["write_token"] != token
    assert (await _put(client, {"time_preference": "night"})).status_code == 200
    client.cookies.clear()
    client.cookies.set("tdt_session", first_cookie)
    assert (await client.get(URL)).json() == {
        "user_id": str(user),
        "write_token": token,
        "saved": True,
        "preferences": DEFAULTS,
    }


async def test_conditional_create_conflict_and_user_scope(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await _reader(client, session)
    first_cookie = client.cookies.get("tdt_session")
    headers = {"If-None-Match": "*"}
    created = await _put(client, {"time_preference": "day"}, headers=headers)
    assert created.status_code == 200
    assert created.json() == {
        "user_id": str(user),
        "write_token": await _token(client),
        "saved": True,
        "preferences": {"time_preference": "day"},
    }
    conflict = await _put(client, {"time_preference": "night"}, headers=headers)
    assert conflict.status_code == 412
    assert conflict.json()["code"] == "appearance_already_saved"
    assert conflict.headers["cache-control"] == "private, no-store"
    assert (await client.get(URL)).json() == created.json()
    assert (await _put(client, DEFAULTS, headers={"If-None-Match": '"etag"'})).status_code == 422
    assert (await client.get(URL)).json() == created.json()
    client.cookies.clear()
    await _reader(client, session)
    assert (await _put(client, {"time_preference": "night"}, headers=headers)).status_code == 200
    client.cookies.clear()
    assert first_cookie is not None
    client.cookies.set("tdt_session", first_cookie)
    assert (await _put(client, DEFAULTS)).status_code == 200
    assert (await client.get(URL)).json() == {
        "user_id": str(user),
        "write_token": await _token(client),
        "saved": True,
        "preferences": DEFAULTS,
    }


async def test_session_switch_read_and_pending_write(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_a = await _reader(client, session)
    cookie_a = client.cookies.get("tdt_session")
    assert cookie_a is not None
    token_a = await _token(client)
    assert (await _put(client, {"time_preference": "day"})).json()["user_id"] == str(user_a)

    client.cookies.clear()
    user_b = await _reader(client, session)
    read_b = await client.get(URL)
    token_b = read_b.json()["write_token"]
    assert token_a != token_b
    assert read_b.json() == {
        "user_id": str(user_b),
        "write_token": token_b,
        "saved": False,
        "preferences": DEFAULTS,
    }

    for headers in ({}, {"X-Appearance-Token": "invalid"}, {"X-Appearance-Token": token_a}):
        rejected = await client.put(URL, json={"time_preference": "night"}, headers=headers)
        assert rejected.status_code == 409
        assert rejected.json()["code"] == "appearance_session_mismatch"
        assert rejected.headers["cache-control"] == "private, no-store"
        assert (await client.get(URL)).json() == read_b.json()

    write_b = await client.put(
        URL, json={"time_preference": "night"}, headers={"X-Appearance-Token": token_b}
    )
    assert write_b.json() == {
        "user_id": str(user_b),
        "write_token": token_b,
        "saved": True,
        "preferences": {"time_preference": "night"},
    }
    assert (await client.get(URL)).json() == write_b.json()

    client.cookies.clear()
    client.cookies.set("tdt_session", cookie_a)
    read_a = await client.get(URL)
    assert read_a.json() == {
        "user_id": str(user_a),
        "write_token": token_a,
        "saved": True,
        "preferences": {"time_preference": "day"},
    }


async def test_concurrent_conditional_creates_have_one_winner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    headers = {"If-None-Match": "*", "X-Appearance-Token": await _token(client)}
    responses = await asyncio.gather(
        client.put(URL, json={"time_preference": "day"}, headers=headers),
        client.put(URL, json={"time_preference": "night"}, headers=headers),
    )
    assert sorted(response.status_code for response in responses) == [200, 412]
    winner = next(response for response in responses if response.status_code == 200)
    assert (await client.get(URL)).json() == winner.json()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"time_preference": "dark"},
        {"time_preference": None},
        {"time_preference": True},
        {"time_preference": "day", "extra": 1},
        {"time_preference": "day", "user_id": "00000000-0000-0000-0000-000000000000"},
    ],
)
async def test_validation(client: httpx.AsyncClient, session: AsyncSession, payload: dict) -> None:
    user = await _reader(client, session)
    assert (await _put(client, payload)).status_code == 422
    assert (await client.get(URL)).json() == {
        "user_id": str(user),
        "write_token": await _token(client),
        "saved": False,
        "preferences": DEFAULTS,
    }


async def test_auth_and_origin(client: httpx.AsyncClient, session: AsyncSession) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.put(URL, json=DEFAULTS)).status_code == 401
    await _reader(client, session)
    assert (
        await client.put(URL, json=DEFAULTS, headers={"Origin": "https://evil.example"})
    ).status_code == 403


@pytest.mark.parametrize("value", ["dark", "", None])
async def test_database_constraint(
    client: httpx.AsyncClient, session: AsyncSession, value: str | None
) -> None:
    user = await _reader(client, session)
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(
                insert(appearance_prefs).values(user_id=user, time_preference=value)
            )


async def test_account_deletion_cascades(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await _reader(client, session)
    assert (await _put(client, DEFAULTS)).status_code == 200
    await session.execute(text("DELETE FROM users WHERE id=:u"), {"u": user})
    await session.commit()
    assert (
        await session.execute(select(appearance_prefs).where(appearance_prefs.c.user_id == user))
    ).first() is None
