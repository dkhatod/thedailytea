"""Account appearance contract, isolation, and database constraints."""

import asyncio

import httpx
import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import appearance_prefs
from tests import test_reader_prefs as reader_tests

_reader = reader_tests._reader
client = reader_tests.client

pytestmark = pytest.mark.slow
URL = "/v1/account/appearance"
DEFAULTS = {"time_preference": "auto"}


def _body(user, prefs, saved):
    return {"user_id": str(user), "saved": saved, "preferences": prefs}


async def _read(client: httpx.AsyncClient) -> tuple[dict, str]:
    response = await client.get(URL)
    assert response.status_code == 200
    return response.json(), response.headers["etag"]


async def _create(
    client: httpx.AsyncClient, payload: dict, headers: dict | None = None
) -> httpx.Response:
    return await client.put(URL, json=payload, headers={**(headers or {}), "If-None-Match": "*"})


async def _replace(
    client: httpx.AsyncClient, payload: dict, headers: dict | None = None
) -> httpx.Response:
    _, etag = await _read(client)
    return await client.put(URL, json=payload, headers={**(headers or {}), "If-Match": etag})


async def test_roundtrip_and_isolation(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await _reader(client, session)
    first_cookie = client.cookies.get("tdt_session")
    assert first_cookie is not None
    body, etag = await _read(client)
    assert body == _body(user, DEFAULTS, False)
    assert etag.startswith('"') and etag.endswith('"') and len(etag) > 10
    response = await client.get(URL)
    assert response.headers["etag"] == etag
    assert response.headers["cache-control"] == "private, no-store"
    assert (
        await session.execute(select(appearance_prefs).where(appearance_prefs.c.user_id == user))
    ).first() is None
    created = await _create(client, {"time_preference": "day"})
    assert created.status_code == 200
    assert created.headers["cache-control"] == "private, no-store"
    created_etag = created.headers["etag"]
    assert created_etag != etag
    assert created.json() == _body(user, {"time_preference": "day"}, True)
    replaced = await client.put(
        URL, json={"time_preference": "night"}, headers={"If-Match": created_etag}
    )
    assert replaced.status_code == 200
    assert replaced.headers["etag"] != created_etag
    assert replaced.json() == _body(user, {"time_preference": "night"}, True)
    assert (await _read(client))[0] == replaced.json()
    client.cookies.clear()
    second_user = await _reader(client, session)
    second_body, second_etag = await _read(client)
    assert second_body == _body(second_user, DEFAULTS, False)
    assert second_etag != etag
    assert (await _create(client, {"time_preference": "night"})).status_code == 200
    client.cookies.clear()
    client.cookies.set("tdt_session", first_cookie)
    assert (await _read(client))[0] == _body(user, {"time_preference": "night"}, True)


async def test_conditional_create_conflict_and_user_scope(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await _reader(client, session)
    first_cookie = client.cookies.get("tdt_session")
    assert first_cookie is not None
    _, etag = await _read(client)
    created = await _create(client, {"time_preference": "day"})
    assert created.status_code == 200
    assert created.json() == _body(user, {"time_preference": "day"}, True)
    conflict = await _create(client, {"time_preference": "night"})
    assert conflict.status_code == 412
    assert conflict.json()["code"] == "precondition_failed"
    assert conflict.json()["category"] == "precondition"
    assert conflict.headers["cache-control"] == "private, no-store"
    assert (await _read(client))[0] == created.json()
    stale = await client.put(URL, json={"time_preference": "night"}, headers={"If-Match": etag})
    assert stale.status_code == 412
    assert stale.json()["code"] == "precondition_failed"
    assert (await _read(client))[0] == created.json()
    assert (await client.put(URL, json={"time_preference": "night"})).status_code == 412
    bad_header = await client.put(
        URL, json={"time_preference": "night"}, headers={"If-None-Match": '"etag"'}
    )
    assert bad_header.status_code == 422
    both = await client.put(
        URL,
        json={"time_preference": "night"},
        headers={"If-Match": created.headers["etag"], "If-None-Match": "*"},
    )
    assert both.status_code == 412
    client.cookies.clear()
    await _reader(client, session)
    assert (await _create(client, {"time_preference": "night"})).status_code == 200
    client.cookies.clear()
    client.cookies.set("tdt_session", first_cookie)
    assert (await _replace(client, DEFAULTS)).status_code == 200


async def test_switched_session_etag_cannot_write(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    cookie_a = client.cookies.get("tdt_session")
    assert cookie_a is not None
    _, etag_a = await _read(client)
    assert (await _create(client, {"time_preference": "day"})).status_code == 200
    _, etag_a_saved = await _read(client)
    client.cookies.clear()
    user_b = await _reader(client, session)
    read_b, etag_b = await _read(client)
    assert read_b == _body(user_b, DEFAULTS, False)
    assert etag_b != etag_a_saved
    for headers in (
        {"If-Match": etag_a_saved},
        {"If-Match": etag_a},
        {"If-None-Match": "*", "If-Match": etag_a},
    ):
        rejected = await client.put(URL, json={"time_preference": "night"}, headers=headers)
        assert rejected.status_code == 412
        assert rejected.json()["code"] == "precondition_failed"
        assert "day" not in rejected.text
        assert (await _read(client))[0] == read_b
    client.cookies.clear()
    client.cookies.set("tdt_session", cookie_a)
    assert (await _read(client))[0]["preferences"] == {"time_preference": "day"}


async def test_concurrent_conditional_creates_have_one_winner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    responses = await asyncio.gather(
        _create(client, {"time_preference": "day"}),
        _create(client, {"time_preference": "night"}),
    )
    assert sorted(response.status_code for response in responses) == [200, 412]
    winner = next(response for response in responses if response.status_code == 200)
    assert (await _read(client))[0] == winner.json()


async def test_concurrent_same_etag_writes_have_one_winner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    assert (await _create(client, {"time_preference": "day"})).status_code == 200
    _, etag = await _read(client)
    headers = {"If-Match": etag}
    responses = await asyncio.gather(
        client.put(URL, json={"time_preference": "night"}, headers=headers),
        client.put(URL, json={"time_preference": "auto"}, headers=headers),
    )
    assert sorted(response.status_code for response in responses) == [200, 412]
    winner = next(response for response in responses if response.status_code == 200)
    assert (await _read(client))[0] == winner.json()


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
    response = await _create(client, payload)
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert (await _read(client))[0] == _body(user, DEFAULTS, False)


async def test_auth_and_origin(client: httpx.AsyncClient, session: AsyncSession) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.put(URL, json=DEFAULTS)).status_code == 401
    await _reader(client, session)
    assert (
        await client.put(
            URL,
            json=DEFAULTS,
            headers={"If-None-Match": "*", "Origin": "https://evil.example"},
        )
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
    assert (await _create(client, DEFAULTS)).status_code == 200
    await session.execute(text("DELETE FROM users WHERE id=:u"), {"u": user})
    await session.commit()
    assert (
        await session.execute(select(appearance_prefs).where(appearance_prefs.c.user_id == user))
    ).first() is None
