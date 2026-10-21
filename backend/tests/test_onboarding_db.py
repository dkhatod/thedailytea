"""Onboarding creates a user-owned starter paper and queues its first edition.

Marked slow because the route exercises Postgres scoping, transaction writes,
unique source reuse, and the job queue.
"""

from __future__ import annotations

import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up

pytestmark = pytest.mark.slow

EXPECTED_FEEDS = {
    "https://platformer.news/feed",
    "https://theankler.substack.com/feed",
    "https://switchedonpop.substack.com/feed",
    "https://www.blackbirdspyplane.com/feed",
    "https://newsletter.doomberg.com/feed",
    "https://velvetnoise.substack.com/feed",
}


async def test_skip_onboarding_creates_front_page_sources_and_compose_job(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    await session.execute(
        text("UPDATE users SET timezone = 'America/New_York' WHERE id = :u"), {"u": user_id}
    )
    await session.commit()

    response = await api.post("/v1/onboarding", json={"skip_setup": True})

    assert response.status_code == 202, response.text
    result = response.json()
    profile_id = uuid.UUID(result["profile_id"])
    assert isinstance(result["job_id"], int)

    profile = (
        await session.execute(
            text(
                "SELECT user_id, layout, schedule, next_compose_at FROM profiles WHERE id = :p"
            ),
            {"p": profile_id},
        )
        .mappings()
        .one()
    )
    assert profile["user_id"] == user_id
    # The scheduler owns the slot from here on (TASK-U0003): the paper starts
    # with its next one, not NULL.
    assert profile["next_compose_at"] is not None
    assert profile["layout"]["name"] == "Front page"
    assert profile["schedule"] == {
        "schema": 1,
        "days": [1, 2, 3, 4, 5],
        "time": "07:00",
        "timezone": "America/New_York",
    }

    sources = await session.execute(
        text(
            "SELECT s.config->>'url' AS feed_url, s.plugin_id, s.tags"
            " FROM profile_sources ps JOIN sources s ON s.id = ps.source_id"
            " WHERE ps.profile_id = :p AND ps.user_id = :u"
        ),
        {"p": profile_id, "u": user_id},
    )
    source_rows = list(sources.mappings())
    assert {row["feed_url"] for row in source_rows} == EXPECTED_FEEDS
    assert all(row["plugin_id"] == "rss" for row in source_rows)
    assert all("substack" in row["tags"] for row in source_rows)

    job = (
        (
            await session.execute(
                text("SELECT kind, state, user_id FROM jobs WHERE id = :id"),
                {"id": result["job_id"]},
            )
        )
        .mappings()
        .one()
    )
    assert (job["kind"], job["state"], job["user_id"]) == ("compose", "pending", user_id)
    onboarded = await session.scalar(
        text("SELECT onboarded_at IS NOT NULL FROM users WHERE id = :u"), {"u": user_id}
    )
    assert onboarded is True


async def test_skip_onboarding_retries_reuse_first_paper_and_active_job(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    await sign_up(api, users)

    first = await api.post("/v1/onboarding", json={"skip_setup": True})
    profile_id = first.json()["profile_id"]
    await session.execute(
        text("UPDATE profiles SET schedule = CAST(:schedule AS jsonb) WHERE id = :p"),
        {
            "schedule": '{"schema":1,"days":[1,2,3,4,5],"time":"09:30","timezone":"UTC"}',
            "p": profile_id,
        },
    )
    await session.commit()
    retry = await api.post("/v1/onboarding", json={"skip_setup": True})

    assert first.status_code == 202, first.text
    assert retry.status_code == 200, retry.text
    assert retry.json() == first.json()
    saved = await session.scalar(
        text("SELECT schedule FROM profiles WHERE id = :p"), {"p": profile_id}
    )
    assert saved["time"] == "09:30"


async def test_skip_onboarding_requires_authentication(api: httpx.AsyncClient) -> None:
    response = await api.post("/v1/onboarding", json={"skip_setup": True})
    assert response.status_code == 401


async def test_catalog_shows_the_approved_starter_sources(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    response = await api.get("/v1/onboarding/catalog")

    assert response.status_code == 200, response.text
    catalog = response.json()
    assert {source["feed_url"] for source in catalog} == EXPECTED_FEEDS
    assert any(source["name"] == "Velvet Noise by Maja" for source in catalog)
    assert {source["genre"] for source in catalog} >= {"music"}
    assert not any("politic" in source["genre"].lower() for source in catalog)


async def test_each_user_gets_separate_starter_paper_and_sources(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    first_user = await sign_up(api, users)
    first = (await api.post("/v1/onboarding", json={"skip_setup": True})).json()
    first_sources = await session.execute(
        text("SELECT id FROM sources WHERE user_id = :u ORDER BY id"), {"u": first_user}
    )
    first_source_ids = set(first_sources.scalars())

    api.cookies.clear()
    second_user = await sign_up(api, users)
    second = (await api.post("/v1/onboarding", json={"skip_setup": True})).json()
    second_sources = await session.execute(
        text("SELECT id FROM sources WHERE user_id = :u ORDER BY id"), {"u": second_user}
    )

    assert first["profile_id"] != second["profile_id"]
    assert first_source_ids.isdisjoint(set(second_sources.scalars()))


async def test_onboarding_rejects_unapproved_catalog_override(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    response = await api.post(
        "/v1/onboarding", json={"skip_setup": True, "sources": ["politics.example"]}
    )
    assert response.status_code == 422
