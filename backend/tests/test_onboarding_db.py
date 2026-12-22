"""Onboarding creates a user-owned paper only from explicitly added sources."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def _paper(api: httpx.AsyncClient) -> str:
    response = await api.put("/v1/onboarding/paper")
    assert response.status_code == 200, response.text
    return response.json()["profile_id"]


async def _source_names(api: httpx.AsyncClient, paper: str) -> list[str]:
    return [source["name"] for source in (await api.get(f"/v1/profiles/{paper}/sources")).json()]


async def test_first_edition_retries_reuse_first_paper_and_active_job(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    await sign_up(api, users)
    paper = await _paper(api)
    assert (
        await api.post(
            "/v1/sources/feed",
            json={"url": "https://hnrss.org/frontpage", "profile_id": paper, "verify": False},
        )
    ).status_code == 201
    first = await api.post("/v1/onboarding", json={})
    assert first.status_code == 202, first.text
    assert first.json()["profile_id"] == paper
    await session.execute(
        text("UPDATE papers SET schedule = CAST(:schedule AS jsonb) WHERE id = :p"),
        {
            "schedule": '{"schema":1,"days":[1,2,3,4,5],"time":"09:30","timezone":"UTC"}',
            "p": paper,
        },
    )
    await session.commit()
    retry = await api.post("/v1/onboarding", json={})

    assert retry.status_code == 200, retry.text
    assert retry.json() == first.json()
    saved = await session.scalar(text("SELECT schedule FROM papers WHERE id = :p"), {"p": paper})
    assert saved["time"] == "09:30"


async def test_onboarding_requires_authentication(api: httpx.AsyncClient) -> None:
    assert (await api.post("/v1/onboarding", json={})).status_code == 401
    assert (await api.put("/v1/onboarding/paper")).status_code == 401


async def test_each_user_gets_separate_paper_and_sources(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    first_user = await sign_up(api, users)
    first_paper = await _paper(api)
    assert (
        await api.post(
            "/v1/sources/feed",
            json={"url": "https://hnrss.org/frontpage", "profile_id": first_paper, "verify": False},
        )
    ).status_code == 201
    first_sources = await session.execute(
        text("SELECT id FROM sources WHERE user_id = :u ORDER BY id"), {"u": first_user}
    )
    first_source_ids = set(first_sources.scalars())

    api.cookies.clear()
    second_user = await sign_up(api, users)
    second_paper = await _paper(api)
    assert (
        await api.post(
            "/v1/sources/feed",
            json={
                "url": "https://hnrss.org/frontpage",
                "profile_id": second_paper,
                "verify": False,
            },
        )
    ).status_code == 201
    second_sources = await session.execute(
        text("SELECT id FROM sources WHERE user_id = :u ORDER BY id"), {"u": second_user}
    )

    assert first_paper != second_paper
    assert first_source_ids.isdisjoint(set(second_sources.scalars()))


async def test_added_source_is_in_the_paper_that_gets_built(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    paper = await _paper(api)
    added = await api.post(
        "/v1/sources/feed",
        json={"url": "https://hnrss.org/frontpage", "profile_id": paper, "verify": False},
    )
    assert added.status_code == 201, added.text
    assert (await api.post("/v1/onboarding", json={})).status_code == 202
    assert await _source_names(api, paper) == ["hnrss"]


async def test_a_removed_source_stays_removed_and_no_defaults_reappear(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    paper = await _paper(api)
    for url in ("https://hnrss.org/frontpage", "https://example.org/other.xml"):
        assert (
            await api.post(
                "/v1/sources/feed",
                json={"url": url, "profile_id": paper, "verify": False},
            )
        ).status_code == 201
    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    doomed = next(source for source in listed if source["name"] == "hnrss")
    assert (await api.delete(f"/v1/profiles/{paper}/sources/{doomed['id']}")).status_code == 204
    assert (await api.put("/v1/onboarding/paper")).status_code == 200
    names = await _source_names(api, paper)
    assert "hnrss" not in names and len(names) == 1
    built = await api.post("/v1/onboarding", json={})
    assert built.status_code == 202, built.text
    assert await _source_names(api, paper) == names


async def test_existing_paper_keeps_its_sources_without_starter_defaults(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    added = await api.post(
        "/v1/sources/feed",
        json={"url": "https://hnrss.org/frontpage", "verify": False},
    )
    assert added.status_code == 201, added.text
    paper = await _paper(api)
    assert await _source_names(api, paper) == ["hnrss"]
    count = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )
    assert count == 1
    assert (await api.put("/v1/onboarding/paper")).json()["profile_id"] == paper
    assert await _source_names(api, paper) == ["hnrss"]
