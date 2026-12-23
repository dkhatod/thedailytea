"""First edition creates its compose job from the paper's linked sources."""

import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.papers import DEFAULT_PAPER_NAME
from tests.feeds import sign_up
from tests.source_add import add_source

pytestmark = pytest.mark.slow


async def test_first_edition_uses_only_the_linked_sources(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    await session.execute(
        text("UPDATE users SET timezone = 'America/New_York' WHERE id = :u"), {"u": user_id}
    )
    await session.commit()
    paper = (await api.put("/v1/onboarding/paper")).json()["profile_id"]
    added = await add_source(
        api, "feed", url="https://hnrss.org/frontpage", profile_id=paper, verify=False
    )
    assert added.status_code == 201, added.text

    response = await api.post("/v1/onboarding", json={})

    assert response.status_code == 202, response.text
    result = response.json()
    profile_id = uuid.UUID(result["profile_id"])
    assert profile_id == uuid.UUID(paper)
    assert isinstance(result["job_id"], int)

    profile = (
        (
            await session.execute(
                text("SELECT user_id, name, schedule, next_compose_at FROM papers WHERE id = :p"),
                {"p": profile_id},
            )
        )
        .mappings()
        .one()
    )
    assert profile["user_id"] == user_id
    assert profile["name"] == DEFAULT_PAPER_NAME
    assert profile["next_compose_at"] is not None
    assert profile["schedule"] == {
        "schema": 1,
        "days": [1, 2, 3, 4, 5],
        "time": "07:00",
        "timezone": "America/New_York",
    }

    sources = await session.execute(
        text(
            "SELECT s.config->>'url' AS feed_url, s.plugin_id, s.tags"
            " FROM paper_sources ps JOIN sources s ON s.id = ps.source_id"
            " WHERE ps.paper_id = :p AND ps.user_id = :u"
        ),
        {"p": profile_id, "u": user_id},
    )
    source_rows = list(sources.mappings())
    assert [row["feed_url"] for row in source_rows] == ["https://hnrss.org/frontpage"]
    assert source_rows[0]["plugin_id"] == "rss"
    assert source_rows[0]["tags"] == ["feed", "article"]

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
