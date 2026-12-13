"""First paper creates its sources and curated compose job."""

import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up
from tests.test_onboarding_db import EXPECTED_FEEDS, EXPECTED_STARTER_NAMES

pytestmark = pytest.mark.slow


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
        (
            await session.execute(
                text(
                    "SELECT user_id, layout, schedule, next_compose_at, composer"
                    " FROM profiles WHERE id = :p"
                ),
                {"p": profile_id},
            )
        )
        .mappings()
        .one()
    )
    assert profile["user_id"] == user_id
    assert profile["composer"] == "curated"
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
    assert {row["feed_url"] for row in source_rows} >= EXPECTED_FEEDS
    assert {row["plugin_id"] for row in source_rows} >= {
        "substack",
        "youtube",
        "google_news",
        "rss",
        "web_recipe",
    }
    assert len(source_rows) == len(EXPECTED_STARTER_NAMES)
    assert all("substack" in row["tags"] for row in source_rows if row["plugin_id"] == "substack")

    job = (
        (
            await session.execute(
                text("SELECT kind, state, user_id, payload FROM jobs WHERE id = :id"),
                {"id": result["job_id"]},
            )
        )
        .mappings()
        .one()
    )
    assert (job["kind"], job["state"], job["user_id"]) == ("compose", "pending", user_id)
    assert job["payload"]["first_edition"] is True
    onboarded = await session.scalar(
        text("SELECT onboarded_at IS NOT NULL FROM users WHERE id = :u"), {"u": user_id}
    )
    assert onboarded is True
