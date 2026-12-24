"""Onboarding never reseeds or renames an existing, restored or cleared paper."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up
from tests.test_onboarding_db import EXPECTED_STARTER_NAMES, _source_names

pytestmark = pytest.mark.slow


async def test_existing_onboarding_paper_keeps_only_its_own_sources(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    old = await api.post(
        "/v1/sources/substack", json={"handle_or_url": "https://platformer.news", "verify": False}
    )
    assert old.status_code == 201, old.text
    paper = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert [(source["alias"], source["plugin_id"]) for source in sources] == [
        ("platformer", "substack")
    ]
    preserved = sources[0]
    await session.execute(
        text(
            "UPDATE source_state SET consecutive_failures = 2 WHERE source_id IN "
            "(SELECT id FROM sources WHERE id = :id AND user_id = :user_id)"
        ),
        {"id": preserved["id"], "user_id": user_id},
    )
    await session.commit()
    assert (await api.get("/v1/onboarding/paper")).json()["profile_id"] == paper
    again = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert [(source["alias"], source["plugin_id"]) for source in again] == [
        ("platformer", "substack")
    ]
    failures = await session.scalar(
        text(
            "SELECT consecutive_failures FROM source_state WHERE source_id IN "
            "(SELECT id FROM sources WHERE id = :id AND user_id = :user_id)"
        ),
        {"id": preserved["id"], "user_id": user_id},
    )
    assert failures == 2
    assert (await api.delete(f"/v1/sources/{preserved['id']}")).status_code == 204
    assert (await api.get("/v1/onboarding/paper")).status_code == 200
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []
    rows = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )
    assert rows == 1


async def test_restored_cleared_paper_is_not_reseeded_or_renamed(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    added = await api.post("/v1/sources/feed", json={"url": "https://hnrss.org/frontpage"})
    assert added.status_code == 201, added.text
    source_id = added.json()["source_id"]
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    custom = '{"schema": 1, "days": [1, 3, 5], "time": "09:30", "timezone": "UTC"}'
    await session.execute(
        text(
            "UPDATE papers SET name = 'Restored paper', schedule = CAST(:schedule AS jsonb)"
            " WHERE id = :p AND user_id = :u"
        ),
        {"schedule": custom, "p": paper, "u": user_id},
    )
    await session.commit()
    assert (await api.delete(f"/v1/profiles/{paper}/sources/{source_id}")).status_code == 204
    assert (await api.delete(f"/v1/sources/{source_id}")).status_code == 204
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []
    before_rows = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )

    prepared = await api.get("/v1/onboarding/paper")

    assert prepared.status_code == 200, prepared.text
    assert prepared.json() == {"profile_id": paper, "name": "Restored paper"}
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []
    after_rows = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )
    assert after_rows == before_rows
    stored = (
        (
            await session.execute(
                text("SELECT name, schedule FROM papers WHERE id = :p AND user_id = :u"),
                {"p": paper, "u": user_id},
            )
        )
        .mappings()
        .one()
    )
    assert stored["name"] == "Restored paper"
    assert stored["schedule"]["time"] == "09:30" and stored["schedule"]["days"] == [1, 3, 5]


async def test_a_paper_cleared_during_onboarding_stays_cleared(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    paper = (await api.get("/v1/onboarding/paper")).json()["profile_id"]
    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert listed
    for source in listed:
        assert (await api.delete(f"/v1/profiles/{paper}/sources/{source['id']}")).status_code == 204
        assert (await api.delete(f"/v1/sources/{source['id']}")).status_code == 204
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []
    before_rows = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )

    prepared = await api.get("/v1/onboarding/paper")

    assert prepared.status_code == 200, prepared.text
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []
    after_rows = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )
    assert after_rows == before_rows


async def test_an_existing_empty_paper_is_not_seeded_or_renamed(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    created = await api.post("/v1/profiles", json={"name": "Empty paper"})
    assert created.status_code == 201, created.text
    paper = created.json()["id"]

    prepared = await api.get("/v1/onboarding/paper")

    assert prepared.status_code == 200, prepared.text
    assert prepared.json() == {"profile_id": paper, "name": "Empty paper"}
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []
    rows = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )
    assert rows == 0


async def test_a_foreign_restored_paper_does_not_block_a_new_users_first_run(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    owner = await sign_up(api, users)
    added = await api.post("/v1/sources/feed", json={"url": "https://hnrss.org/frontpage"})
    source_id = added.json()["source_id"]
    owner_paper = (await api.get("/v1/profiles/default")).json()["id"]
    await session.execute(
        text("UPDATE papers SET name = 'Restored paper' WHERE id = :p AND user_id = :u"),
        {"p": owner_paper, "u": owner},
    )
    await session.commit()
    await api.delete(f"/v1/profiles/{owner_paper}/sources/{source_id}")
    await api.delete(f"/v1/sources/{source_id}")
    owner_prepared = await api.get("/v1/onboarding/paper")
    assert owner_prepared.status_code == 200, owner_prepared.text

    api.cookies.clear()
    newcomer = await sign_up(api, users)
    prepared = await api.get("/v1/onboarding/paper")

    assert prepared.status_code == 200, prepared.text
    new_paper = prepared.json()["profile_id"]
    assert new_paper != owner_paper
    names = await _source_names(api, new_paper)
    assert set(names) == EXPECTED_STARTER_NAMES
    assert (
        await session.scalar(text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": owner})
        == 1
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM paper_sources WHERE user_id = :u AND paper_id = :p"),
            {"u": owner, "p": owner_paper},
        )
        == 0
    )
    assert (
        await session.scalar(
            text("SELECT name FROM papers WHERE user_id = :u AND id = :p"),
            {"u": owner, "p": owner_paper},
        )
        == "Restored paper"
    )
    assert await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": newcomer}
    ) == len(EXPECTED_STARTER_NAMES)
