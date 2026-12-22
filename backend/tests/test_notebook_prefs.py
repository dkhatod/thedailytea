"""Account notebook preferences contract (ADR-0026)."""

import asyncio

import httpx2 as httpx
import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notebook_prefs import notebook_prefs
from tests import test_reader_prefs as reader_tests

_reader = reader_tests._reader
client = reader_tests.client
# No `database` re-export: it would shadow the identical one in `conftest.py`.

pytestmark = pytest.mark.slow
DEFAULTS = {
    "theme": "light",
    "accent": "default",
    "font": "serif",
    "size": 19,
    "width": "focused",
    "density": "comfortable",
    "source_mode": False,
}
URL = "/v1/notebook/prefs"


async def test_defaults_do_not_write(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await _reader(client, session)
    assert (await client.get(URL)).json() == {
        "user_id": str(user),
        "saved": False,
        "preferences": DEFAULTS,
    }
    assert (
        await session.execute(
            text("SELECT count(*) FROM notebook_prefs WHERE user_id=:u"), {"u": user}
        )
    ).scalar_one() == 0


async def test_roundtrip_isolation_and_conditional_import(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await _reader(client, session)
    changed = {**DEFAULTS, "theme": "night", "size": 25, "source_mode": True}
    result = await client.put(URL + "?only_if_unset=true", json=changed)
    assert result.status_code == 200
    assert result.json() == {"user_id": str(user), "saved": True, "preferences": changed}
    assert (await client.put(URL + "?only_if_unset=true", json=DEFAULTS)).json() == result.json()
    assert (await client.get(URL)).json() == result.json()
    assert (await client.put(URL, json=DEFAULTS)).json()["preferences"] == DEFAULTS
    client.cookies.clear()
    await _reader(client, session)
    assert (await client.get(URL)).json()["saved"] is False


@pytest.mark.parametrize(
    "change",
    [
        {"theme": "dark"},
        {"accent": "red"},
        {"font": "comic"},
        {"size": 14},
        {"size": 26},
        {"size": 19.5},
        {"size": True},
        {"width": "wide"},
        {"density": "dense"},
        {"source_mode": "true"},
        {"marginWidth": 400},
    ],
)
async def test_validation(client: httpx.AsyncClient, session: AsyncSession, change: dict) -> None:
    await _reader(client, session)
    assert (await client.put(URL, json={**DEFAULTS, **change})).status_code == 422


async def test_auth_and_origin(client: httpx.AsyncClient, session: AsyncSession) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.put(URL, json=DEFAULTS)).status_code == 401
    await _reader(client, session)
    assert (
        await client.put(URL, json=DEFAULTS, headers={"Origin": "https://evil.example"})
    ).status_code == 403
    assert (await client.put(URL, json={"theme": "light"})).status_code == 422


async def test_concurrent_import(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await _reader(client, session)
    results = await asyncio.gather(
        *(
            client.put(URL + "?only_if_unset=true", json={**DEFAULTS, "size": size})
            for size in (15, 25)
        )
    )
    assert all(r.status_code == 200 for r in results)
    assert results[0].json() == results[1].json()


@pytest.mark.parametrize(
    "change",
    [
        {"theme": "bad"},
        {"accent": "bad"},
        {"font": "bad"},
        {"size": 14},
        {"size": 26},
        {"width": "bad"},
        {"density": "bad"},
        {"source_mode": None},
    ],
)
async def test_database_checks(
    client: httpx.AsyncClient, session: AsyncSession, change: dict
) -> None:
    user = await _reader(client, session)
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(
                insert(notebook_prefs).values(user_id=user, **{**DEFAULTS, **change})
            )


async def test_account_deletion_cascades(client: httpx.AsyncClient, session: AsyncSession) -> None:
    user = await _reader(client, session)
    assert (await client.put(URL, json=DEFAULTS)).status_code == 200
    await session.execute(text("DELETE FROM users WHERE id=:u"), {"u": user})
    await session.commit()
    assert (
        await session.execute(select(notebook_prefs).where(notebook_prefs.c.user_id == user))
    ).first() is None
