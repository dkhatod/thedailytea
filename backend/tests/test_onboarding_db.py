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
        (
            await session.execute(
                text(
                    "SELECT user_id, layout, schedule, next_compose_at FROM profiles WHERE id = :p"
                ),
                {"p": profile_id},
            )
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
    assert all(row["plugin_id"] == "substack" for row in source_rows)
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


async def _source_names(api: httpx.AsyncClient, profile_id: str) -> list[str]:
    return [s["name"] for s in (await api.get(f"/v1/profiles/{profile_id}/sources")).json()]


async def test_setup_opens_on_the_default_paper_with_the_starters_already_followed(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)

    r = await api.get("/v1/onboarding/paper")
    assert r.status_code == 200, r.text
    profile_id = r.json()["profile_id"]
    assert len(await _source_names(api, profile_id)) == 6

    # Opening it builds nothing: no job, and the user is not onboarded yet.
    jobs = await session.execute(
        text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
    )
    assert jobs.scalar_one() == 0
    onboarded = await session.execute(
        text("SELECT onboarded_at FROM users WHERE id = :u"), {"u": user_id}
    )
    assert onboarded.scalar_one() is None

    # Again: the same paper, the same six.
    again = await api.get("/v1/onboarding/paper")
    assert again.json()["profile_id"] == profile_id
    assert len(await _source_names(api, profile_id)) == 6


async def test_a_starter_removed_during_setup_stays_removed(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    profile_id = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    listed = (await api.get(f"/v1/profiles/{profile_id}/sources")).json()
    doomed = next(s for s in listed if s["name"] == "Doomberg")
    assert (await api.delete(f"/v1/sources/{doomed['id']}")).status_code == 204

    # Coming back to setup, or building the paper, does not bring it back.
    assert (await api.get("/v1/onboarding/paper")).status_code == 200
    assert "Doomberg" not in await _source_names(api, profile_id)

    built = await api.post("/v1/onboarding", json={"skip_setup": True})
    assert built.status_code == 202, built.text
    assert built.json()["profile_id"] == profile_id
    names = await _source_names(api, profile_id)
    assert len(names) == 5
    assert "Doomberg" not in names
    onboarded = await session.execute(
        text("SELECT onboarded_at FROM users WHERE id = :u"), {"u": user_id}
    )
    assert onboarded.scalar_one() is not None


async def test_a_source_added_during_setup_is_in_the_paper_that_gets_built(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    profile_id = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    added = await api.post("/v1/sources/feed", json={"url": "https://hnrss.org/frontpage"})
    assert added.status_code == 201, added.text

    await api.post("/v1/onboarding", json={"skip_setup": True})
    names = await _source_names(api, profile_id)
    assert len(names) == 7
    assert "hnrss" in names


async def test_setup_paper_requires_authentication(api: httpx.AsyncClient) -> None:
    assert (await api.get("/v1/onboarding/paper")).status_code == 401


async def test_a_schedule_chosen_during_setup_survives_opening_setup_again(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """Issue 109: setup has a delivery step, so reopening it must not reset the schedule."""
    await sign_up(api, users)
    profile_id = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    chosen = await api.put(
        f"/v1/profiles/{profile_id}/schedule", json={"days": [6, 7], "time": "09:30"}
    )
    assert chosen.status_code == 200, chosen.text

    assert (await api.get("/v1/onboarding/paper")).status_code == 200
    assert (await api.post("/v1/onboarding", json={"skip_setup": True})).status_code == 202

    schedule = (await api.get(f"/v1/profiles/{profile_id}/schedule")).json()
    assert (schedule["days"], schedule["time"]) == ([6, 7], "09:30")


async def test_a_bare_paper_made_before_setup_is_still_brought_onto_the_default(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    """A paper the old stand-in made, with no sources yet, is reset once when setup opens."""
    user_id = await sign_up(api, users)
    bare = (await api.get("/v1/profiles/default")).json()["id"]
    await session.execute(
        text("UPDATE profiles SET name = 'Untitled' WHERE id = :p AND user_id = :u"),
        {"p": bare, "u": user_id},
    )
    await session.commit()

    opened = (await api.get("/v1/onboarding/paper")).json()
    assert opened["profile_id"] == bare
    name = await session.execute(text("SELECT name FROM profiles WHERE id = :p"), {"p": bare})
    assert name.scalar_one() == "My paper"
    assert len(await _source_names(api, bare)) == 6
