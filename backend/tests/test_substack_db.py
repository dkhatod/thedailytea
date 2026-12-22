"""Add a Substack and refresh a paper's sources, against a real Postgres.

Drives the real API (ASGI), the real ingest service, the real RSS plugin and
the real fetch-layer guard. Only the network is faked: see `tests.feeds`.
Fixtures (`api`, `users`, `web`, `plugins`) are in `conftest.py`.

Marked `slow`: composite foreign keys, the total config-hash index and
`ON CONFLICT` are Postgres behaviour (docs/testing-and-deployment.md §1).
"""

from __future__ import annotations

import uuid

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up

pytestmark = pytest.mark.slow


# --- Add a Substack -----------------------------------------------------------


async def test_add_substack_links_a_substack_source_to_the_default_paper(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "@demo"})
    assert r.status_code == 201, r.text
    added = r.json()
    assert added["feed_url"] == "https://demo.substack.com/feed"
    assert added["alias"] == "demo"
    assert added["created"] is True

    paper = (await api.get("/v1/profiles/default")).json()
    assert paper["id"] == added["profile_id"]

    sources = (await api.get(f"/v1/profiles/{paper['id']}/sources")).json()
    assert len(sources) == 1
    assert sources[0]["plugin_id"] == "substack"
    assert sources[0]["feed_url"] == "https://demo.substack.com/feed"
    assert sources[0]["health"] == "unknown"
    assert sources[0]["last_run_status"] is None


async def test_default_paper_is_scheduled_in_the_users_timezone(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    name = f"s{uuid.uuid4().hex[:12]}"
    users.append(name)
    r = await api.post(
        "/v1/signup",
        json={
            "username": name,
            "password": "correct horse battery staple",
            "timezone": "Asia/Tokyo",
        },
    )
    assert r.status_code == 201, r.text
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    row = await session.execute(text("SELECT schedule FROM profiles WHERE id = :p"), {"p": paper})
    schedule = row.scalar_one()
    assert schedule["timezone"] == "Asia/Tokyo"
    assert schedule["days"] == [1, 2, 3, 4, 5]


async def test_following_the_same_substack_twice_reuses_the_source(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    first = (await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})).json()
    second = (
        await api.post(
            "/v1/sources/substack", json={"handle_or_url": "https://demo.substack.com/p/x"}
        )
    ).json()
    assert second["source_id"] == first["source_id"]
    assert second["alias"] == "demo"
    assert second["created"] is False
    paper = (await api.get("/v1/profiles/default")).json()
    assert len((await api.get(f"/v1/profiles/{paper['id']}/sources")).json()) == 1


async def test_two_publications_with_one_alias_get_distinct_aliases(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    a = (await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})).json()
    b = (
        await api.post("/v1/sources/substack", json={"handle_or_url": "https://www.demo.com"})
    ).json()
    assert a["alias"] == "demo"
    assert b["alias"] == "demo-2"


async def test_invalid_substack_is_a_422_problem(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "not a handle!"})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "invalid_source"


async def test_routes_need_a_session(api: httpx.AsyncClient) -> None:
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert r.status_code == 401
    assert (await api.get("/v1/profiles/default")).status_code == 401


async def test_another_users_paper_is_404(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    theirs = (await api.get("/v1/profiles/default")).json()["id"]
    api.cookies.clear()
    await sign_up(api, users)
    assert (await api.get(f"/v1/profiles/{theirs}/sources")).status_code == 404
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo", "profile_id": theirs})
    assert r.status_code == 404


async def test_cross_origin_post_is_refused(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    r = await api.post(
        "/v1/sources/substack",
        json={"handle_or_url": "demo"},
        headers={"Origin": "https://evil.example"},
    )
    assert r.status_code == 403
