"""Following a feed into one paper: /v1/sources/feed and its paper links.

ADR-0150 separates the account source's lifecycle from a paper's membership: one
row carries the feed's fetch health, while each paper links to it, opens and
closes its own follow episode, and an account-wide archive is disablement, not
an unlink. Real Postgres, real routes, and a patched feed check.
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.repositories.sources import SourceRepository
from tests.compose_fixtures import seed_profile, seed_source
from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import follow_episodes, make_paper, read_link, reader
from tests.support import make_user

pytestmark = pytest.mark.slow


async def test_adding_and_removing_a_source_affects_only_the_selected_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The real add and remove routes respect the addressed paper, not the default."""
    user_id = await reader(client, session)
    first = await make_paper(session, user_id)
    second = await make_paper(session, user_id)
    await session.commit()

    added = await client.post(
        "/v1/sources/feed",
        json={
            "url": "https://example.org/isolated-feed.xml",
            "profile_id": str(second),
            "verify": False,
        },
    )
    assert added.status_code == 201, added.text
    source_id = uuid.UUID(added.json()["source_id"])
    assert added.json()["profile_id"] == str(second)
    assert await read_link(session, user_id, first, source_id) is None
    assert await read_link(session, user_id, second, source_id) is not None

    first_sources = await client.get(f"/v1/profiles/{first}/sources")
    second_sources = await client.get(f"/v1/profiles/{second}/sources")
    assert first_sources.status_code == second_sources.status_code == 200
    assert str(source_id) not in {source["id"] for source in first_sources.json()}
    assert str(source_id) in {source["id"] for source in second_sources.json()}

    assert (await client.delete(f"/v1/profiles/{second}/sources/{source_id}")).status_code == 204
    assert await read_link(session, user_id, first, source_id) is None
    assert await read_link(session, user_id, second, source_id) is None


async def test_follow_episodes_open_close_and_reopen_per_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice B2: link opens an episode, per-paper unlink closes only that
    paper's, retry opens none, refollow opens a new one, and account-wide
    archive (disablement) closes nothing."""
    user_id = await reader(client, session)
    first = await make_paper(session, user_id)
    second = await make_paper(session, user_id)
    await session.commit()

    async def follow(paper: uuid.UUID) -> httpx.Response:
        return await client.post(
            "/v1/sources/feed",
            json={
                "url": "https://example.org/episode-feed.xml",
                "profile_id": str(paper),
                "verify": False,
            },
        )

    added_first = await follow(first)
    assert added_first.status_code == 201, added_first.text
    source_id = uuid.UUID(added_first.json()["source_id"])
    assert (await follow(second)).status_code == 201
    first_eps = await follow_episodes(session, user_id, first, source_id)
    second_eps = await follow_episodes(session, user_id, second, source_id)
    assert [is_open for _, is_open in first_eps] == [True]
    assert [is_open for _, is_open in second_eps] == [True]

    # A retry of the same follow opens nothing.
    assert (await follow(first)).status_code == 201
    assert await follow_episodes(session, user_id, first, source_id) == first_eps

    # Unlink from the first paper closes only its episode.
    assert (await client.delete(f"/v1/profiles/{first}/sources/{source_id}")).status_code == 204
    first_after = await follow_episodes(session, user_id, first, source_id)
    assert [is_open for _, is_open in first_after] == [False]
    assert first_after[0][0] == first_eps[0][0]
    assert await follow_episodes(session, user_id, second, source_id) == second_eps

    # Refollow opens a new episode; the closed one is history, not rewritten.
    assert (await follow(first)).status_code == 201
    reopened = await follow_episodes(session, user_id, first, source_id)
    assert [is_open for _, is_open in reopened] == [False, True]
    assert reopened[0][0] == first_eps[0][0]
    assert reopened[1][0] != first_eps[0][0]

    # Account-wide archive is disablement, not unlink: episodes stay open.
    assert (await client.delete(f"/v1/sources/{source_id}")).status_code == 204
    assert [
        is_open for _, is_open in await follow_episodes(session, user_id, first, source_id)
    ] == [
        False,
        True,
    ]
    assert await follow_episodes(session, user_id, second, source_id) == second_eps


async def test_existing_feed_is_a_new_follow_only_once_per_paper(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = await reader(client, session)
    first = await make_paper(session, user_id)
    second = await make_paper(session, user_id)
    await session.commit()

    feed = {"url": "https://example.org/shared.xml", "verify": True}

    async def follow(paper: uuid.UUID) -> httpx.Response:
        return await client.post(
            "/v1/sources/feed",
            json={**feed, "profile_id": str(paper)},
        )

    # A failed first-fetch check can archive the source for every paper.
    check = AsyncMock(return_value=True)
    monkeypatch.setattr("app.api.v1.sources.verify_new_source", check)
    original = await follow(first)
    assert original.status_code == 201, original.text
    assert original.json()["checked"] is True
    source_id = uuid.UUID(original.json()["source_id"])
    original_link = await read_link(session, user_id, first, source_id)
    assert original_link is not None
    added = await follow(second)
    assert added.status_code == 201, added.text
    assert added.json()["checked"] is False
    assert added.json()["created"] is False
    assert added.json()["already_following"] is False
    assert added.json()["source_id"] == str(source_id)
    assert await read_link(session, user_id, second, source_id) is not None
    repeated = await follow(second)
    assert repeated.json()["already_following"] is True
    assert repeated.json()["alias"] == added.json()["alias"]
    assert await read_link(session, user_id, first, source_id) == original_link
    check.assert_awaited_once()


async def test_adding_existing_feed_to_second_paper_preserves_shared_health(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Brief A + ADR-0150 remaining effect: reusing an active source for a
    second paper must not reset its shared fetch health or failure count,
    and must not run another verification check."""
    user_id = await reader(client, session)
    first = await make_paper(session, user_id)
    second = await make_paper(session, user_id)
    await session.commit()

    async def follow(paper: uuid.UUID) -> httpx.Response:
        return await client.post(
            "/v1/sources/feed",
            json={
                "url": "https://example.org/shared-health.xml",
                "verify": True,
                "profile_id": str(paper),
            },
        )

    check = AsyncMock(return_value=True)
    monkeypatch.setattr("app.api.v1.sources.verify_new_source", check)
    original = await follow(first)
    assert original.status_code == 201, original.text
    source_id = uuid.UUID(original.json()["source_id"])

    repo = SourceRepository(session, user_id=user_id)
    await repo.record_outcome(source_id, ok=False)
    await repo.record_outcome(source_id, ok=False)
    await session.commit()
    before = await SourceRepository(session, user_id=user_id).get(source_id)
    assert (before.health, before.consecutive_failures) == ("degraded", 2)

    added = await follow(second)
    assert added.status_code == 201, added.text
    assert added.json()["already_following"] is False
    assert added.json()["checked"] is False
    await session.commit()
    after = await SourceRepository(session, user_id=user_id).get(source_id)
    assert (after.health, after.consecutive_failures) == ("degraded", 2)
    check.assert_awaited_once()

    repeated = await follow(second)
    assert repeated.json()["already_following"] is True
    await session.commit()
    retried = await SourceRepository(session, user_id=user_id).get(source_id)
    assert (retried.health, retried.consecutive_failures) == ("degraded", 2)
    check.assert_awaited_once()


async def test_concurrent_identical_links_yield_one_row_and_stable_alias(
    session: AsyncSession, database: Database, cleanup: list[uuid.UUID]
) -> None:
    """Brief A race: identical adds in separate sessions insert one link;
    the loser gets the winner's alias with inserted=False, not an error.

    This case drives the repository on its own sessions, not the app, so it
    takes no `client` — and therefore no `client` teardown. `cleanup` owns the
    rows it commits (the link also opens a follow episode; that cascades from
    the paper).
    """
    import asyncio

    user_id = await make_user(session)
    cleanup.append(user_id)
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.commit()

    async def link_once() -> tuple[str, bool]:
        async with database.session_factory() as s:
            result = await SourceRepository(s, user_id=user_id).link(
                profile_id=profile, source_id=source_id, alias="alpha"
            )
            await s.commit()
            return result

    (alias1, added1), (alias2, added2) = await asyncio.gather(link_once(), link_once())
    assert alias1 == alias2
    assert sorted([added1, added2]) == [False, True]
    count = await session.execute(
        text("SELECT count(*) FROM profile_sources WHERE profile_id = :p"), {"p": profile}
    )
    assert count.scalar_one() == 1


async def test_stale_archive_token_cannot_archive_a_restored_source(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """Brief A stale check: a verification holding the pre-restore token
    must not archive the source the reader has since restored.

    No `client` here either: `cleanup` is what deletes the source this case
    commits, the same way every other repository-level case does.
    """
    user_id = await make_user(session)
    cleanup.append(user_id)
    repo = SourceRepository(session, user_id=user_id)
    identity = {
        "plugin_id": "test",
        "name": "Token feed",
        "config": {"url": "https://example.org/token.xml"},
        "config_hash": f"token-{uuid.uuid4().hex}",
        "tags": [],
    }
    source_id, created, restored, stale_token = await repo.create_or_unarchive(**identity)
    assert (created, restored) == (True, False)
    await session.commit()

    await repo.archive(source_id)
    await session.commit()
    source_id2, created2, restored2, fresh_token = await repo.create_or_unarchive(**identity)
    assert source_id2 == source_id
    assert (created2, restored2) == (False, True)
    await session.commit()

    assert await repo.archive_if_unchanged(source_id, expected_updated_at=stale_token) is False
    await session.commit()
    assert (await repo.get(source_id)).archived is False

    assert await repo.archive_if_unchanged(source_id, expected_updated_at=fresh_token) is True
    await session.commit()
    assert (await repo.get(source_id)).archived is True
