"""Notebook preference ETag preconditions, isolation and concurrency."""

import asyncio

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tests import test_reader_prefs as reader_tests

_reader = reader_tests._reader
client = reader_tests.client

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


async def _read(client: httpx.AsyncClient) -> tuple[dict, str]:
    response = await client.get(URL)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    return response.json(), response.headers["etag"]


async def _create(
    client: httpx.AsyncClient, payload: dict, headers: dict | None = None
) -> httpx.Response:
    return await client.put(URL, json=payload, headers={**(headers or {}), "If-None-Match": "*"})


async def test_roundtrip_isolation_and_preconditions(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await _reader(client, session)
    changed = {**DEFAULTS, "theme": "night", "size": 25, "source_mode": True}
    result = await _create(client, changed)
    assert result.status_code == 200
    assert result.json() == {"user_id": str(user), "saved": True, "preferences": changed}
    assert (await _create(client, DEFAULTS)).status_code == 412
    conflict = await _create(client, DEFAULTS)
    assert conflict.json()["code"] == "precondition_failed"
    assert (await _read(client))[0] == result.json()
    missing = await client.put(URL, json=DEFAULTS)
    assert missing.status_code == 412
    replaced = await client.put(URL, json=DEFAULTS, headers={"If-Match": result.headers["etag"]})
    assert replaced.status_code == 200
    assert replaced.json()["preferences"] == DEFAULTS
    stale = await client.put(URL, json=changed, headers={"If-Match": result.headers["etag"]})
    assert stale.status_code == 412
    assert stale.json()["code"] == "precondition_failed"
    assert (await _read(client))[0] == replaced.json()
    client.cookies.clear()
    other = await _reader(client, session)
    other_body, other_etag = await _read(client)
    assert other_body == {"user_id": str(other), "saved": False, "preferences": DEFAULTS}
    assert other_etag != replaced.headers["etag"]
    assert (await _create(client, {**DEFAULTS, "theme": "sepia"})).status_code == 200


async def test_concurrent_create_has_one_winner(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    results = await asyncio.gather(
        _create(client, {**DEFAULTS, "size": 15}),
        _create(client, {**DEFAULTS, "size": 25}),
    )
    assert sorted(result.status_code for result in results) == [200, 412]
    winner = next(result for result in results if result.status_code == 200)
    assert (await _read(client))[0] == winner.json()
