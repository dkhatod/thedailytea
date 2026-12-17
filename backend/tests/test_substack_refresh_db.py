"""Refresh a paper's Substack sources through real ingest, against a real Postgres.

Drives the real API (ASGI), the real ingest service and the real fetch guard;
only the network is faked. Marked `slow`: Postgres `ON CONFLICT` and the total
config-hash index are part of what these tests prove.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.repositories.sources import SOURCE_FAILURE_THRESHOLD, SourceRepository
from app.services.ingest import run_ingest
from app.services.refresh import refresh_profile_sources
from tests.feeds import FakeWeb, feed, sign_up

pytestmark = pytest.mark.slow


# --- Refresh (ingest before a manual compose) ----------------------------------


async def _paper_with(
    api: httpx.AsyncClient, users: list[str], *handles: str
) -> tuple[uuid.UUID, uuid.UUID]:
    user_id = await sign_up(api, users)
    for handle in handles:
        r = await api.post("/v1/sources/substack", json={"handle_or_url": handle})
        assert r.status_code == 201
    paper = (await api.get("/v1/profiles/default")).json()
    return user_id, uuid.UUID(paper["id"])


async def _titles(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    rows = await session.execute(
        text("SELECT title FROM item_versions WHERE user_id = :u ORDER BY title"), {"u": user_id}
    )
    return list(rows.scalars())


async def test_refresh_ingests_posts_and_skips_unchanged_ones(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    user_id, paper = await _paper_with(api, users, "demo")
    web.bodies["demo.substack.com"] = feed(("two", "Second post"), ("one", "First post"))

    async with web.client() as http:
        (result,) = await refresh_profile_sources(
            database.session_factory, user_id=user_id, profile_id=paper, plugins=plugins, http=http
        )
    assert (result.status, result.items_seen, result.items_new) == ("ok", 2, 2)
    assert await _titles(session, user_id) == ["First post", "Second post"]

    # Unchanged content writes no new version; a new post writes one.
    web.bodies["demo.substack.com"] = feed(
        ("three", "Third post"), ("two", "Second post"), ("one", "First post")
    )
    async with web.client() as http:
        (result,) = await refresh_profile_sources(
            database.session_factory, user_id=user_id, profile_id=paper, plugins=plugins, http=http
        )
    assert (result.items_seen, result.items_new) == (3, 1)
    assert await _titles(session, user_id) == ["First post", "Second post", "Third post"]

    sources = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert (sources[0]["health"], sources[0]["last_run_status"]) == ("ok", "ok")
    canonical = await session.execute(
        text("SELECT canonical_url FROM item_versions WHERE user_id = :u AND title = 'Third post'"),
        {"u": user_id},
    )
    assert canonical.scalar_one() == "https://demo.substack.com/p/three"


async def test_a_failing_source_fails_alone(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    user_id, paper = await _paper_with(api, users, "good", "broken")
    web.bodies["good.substack.com"] = feed(("ok", "Good post"))
    web.bodies["broken.substack.com"] = None  # 500

    async with web.client() as http:
        results = await refresh_profile_sources(
            database.session_factory, user_id=user_id, profile_id=paper, plugins=plugins, http=http
        )
    assert sorted((r.status, r.error_code) for r in results) == [
        ("failed", "unreachable"),
        ("ok", None),
    ]
    assert await _titles(session, user_id) == ["Good post"]
    by_alias = {s["alias"]: s for s in (await api.get(f"/v1/profiles/{paper}/sources")).json()}
    assert by_alias["broken"]["health"] == "degraded"
    assert by_alias["broken"]["last_run_error"] == "unreachable"
    assert by_alias["good"]["health"] == "ok"


async def test_a_slow_source_is_cut_off_at_the_deadline(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    user_id, paper = await _paper_with(api, users, "fast", "slow")
    web.bodies["fast.substack.com"] = feed(("ok", "Fast post"))
    web.bodies["slow.substack.com"] = "hang"

    before = dt.datetime.now(dt.UTC)
    async with web.client() as http:
        results = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=1.0,
        )
    after = dt.datetime.now(dt.UTC)
    assert [r.status for r in results] == ["ok"]
    assert await _titles(session, user_id) == ["Fast post"]

    deferred = (
        await session.execute(
            text(
                "SELECT st.next_fetch_at FROM source_state st"
                " JOIN sources s ON s.id = st.source_id"
                " WHERE s.user_id = :u AND st.next_fetch_at IS NOT NULL"
            ),
            {"u": user_id},
        )
    ).all()
    assert len(deferred) == 1, "the cut source got no next attempt"
    when = deferred[0][0]
    assert before + dt.timedelta(seconds=300) <= when <= after + dt.timedelta(seconds=300)

    web.requests.clear()
    async with web.client() as http:
        again = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=1.0,
        )
    assert [r.status for r in again] == ["ok"]
    assert "slow.substack.com" not in web.requests, (
        "the deferred source was fetched inside its window"
    )


async def test_a_cut_source_rolls_back_its_uncommitted_rows_and_keeps_its_deferral(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One transaction per source, committed only after `run_ingest` returns (ADR-0091 am. 03)."""
    user_id, paper = await _paper_with(api, users, "slow")
    name_before = (
        await session.execute(text("SELECT name FROM sources WHERE user_id = :u"), {"u": user_id})
    ).scalar_one()

    async def store_then_hang(session: AsyncSession, *, source_id: uuid.UUID, **kwargs: object):
        await session.execute(
            text("UPDATE sources SET name = 'should-roll-back' WHERE id = :id"), {"id": source_id}
        )
        await asyncio.sleep(10)

    monkeypatch.setattr("app.services.refresh.run_ingest", store_then_hang)
    async with web.client() as http:
        await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=0.05,
        )
    row = (
        await session.execute(
            text(
                "SELECT s.name, st.next_fetch_at FROM sources s"
                " LEFT JOIN source_state st ON st.source_id = s.id WHERE s.user_id = :u"
            ),
            {"u": user_id},
        )
    ).one()
    assert row[0] == name_before, "the cancelled source's uncommitted row stayed stored"
    assert row[1] is not None, "the deferral was not committed in its own session"


async def test_disabled_source_is_skipped_without_a_run_or_health(
    api: httpx.AsyncClient,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    user_id, _ = await _paper_with(api, users, "demo")
    await session.execute(
        text("UPDATE sources SET enabled = false WHERE user_id = :u"), {"u": user_id}
    )
    source_id = (
        await session.execute(text("SELECT id FROM sources WHERE user_id = :u"), {"u": user_id})
    ).scalar_one()

    async with web.client() as http:
        result = await run_ingest(
            session, user_id=user_id, source_id=source_id, plugins=plugins, http=http
        )

    assert (result.status, result.error_code) == ("skipped", None)
    runs = await session.execute(
        text("SELECT count(*) FROM source_runs WHERE user_id = :u"), {"u": user_id}
    )
    assert runs.scalar_one() == 0
    state = (
        await session.execute(
            text(
                "SELECT st.health, st.consecutive_failures FROM source_state st"
                " JOIN sources s ON s.id = st.source_id WHERE s.user_id = :u"
            ),
            {"u": user_id},
        )
    ).one()
    assert (state[0], state[1]) == ("unknown", 0)


async def test_source_health_failure_threshold_and_recovery(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    source = (await api.post("/v1/sources/substack", json={"handle_or_url": "health-test"})).json()
    source_id = uuid.UUID(source["source_id"])
    repository = SourceRepository(session, user_id=user_id)
    assert SOURCE_FAILURE_THRESHOLD == 3
    for count, health in [(1, "degraded"), (2, "degraded"), (3, "failed"), (4, "failed")]:
        await repository.record_outcome(source_id, ok=False)
        row = (
            await session.execute(
                text("SELECT health, consecutive_failures FROM source_state WHERE source_id = :id"),
                {"id": source_id},
            )
        ).one()
        assert tuple(row) == (health, count)
    await repository.record_outcome(source_id, ok=True)
    row = (
        await session.execute(
            text("SELECT health, consecutive_failures FROM source_state WHERE source_id = :id"),
            {"id": source_id},
        )
    ).one()
    assert tuple(row) == ("ok", 0)


async def test_refollow_resets_stale_failure_state(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    first = (await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})).json()
    assert first["created"] is True

    # Simulate a source that failed and was then archived.
    await session.execute(
        text("UPDATE sources SET archived_at = now() WHERE id = :i AND user_id = :u"),
        {"i": first["source_id"], "u": user_id},
    )
    await session.execute(
        text(
            "UPDATE source_state SET health = 'failed', consecutive_failures = 3"
            " WHERE source_id = :i"
        ),
        {"i": first["source_id"]},
    )
    # Commit: the API's ON CONFLICT update would block on these rows otherwise.
    await session.commit()

    second = (await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})).json()
    assert second["created"] is False

    state = (
        await session.execute(
            text(
                "SELECT st.health, st.consecutive_failures FROM source_state st"
                " JOIN sources s ON s.id = st.source_id WHERE s.user_id = :u"
            ),
            {"u": user_id},
        )
    ).one()
    assert (state[0], state[1]) == ("unknown", 0)


async def test_refresh_of_an_empty_paper_does_nothing(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    user_id, paper = await _paper_with(api, users)
    async with web.client() as http:
        assert (
            await refresh_profile_sources(
                database.session_factory,
                user_id=user_id,
                profile_id=paper,
                plugins=plugins,
                http=http,
            )
            == []
        )


async def test_a_writers_profile_link_follows_the_publication_it_writes(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """ADR-0077 end to end: `substack.com/@writer` is added through the API as
    the profile itself, and the refresh reads the publication the profile names
    (`writersdesk`), which is not the handle."""
    await sign_up(api, users)
    r = await api.post(
        "/v1/sources/substack",
        json={"handle_or_url": "https://substack.com/@Writer", "verify": False},
    )
    assert r.status_code == 201, r.text
    added = r.json()
    assert added["feed_url"] == "https://substack.com/@writer"
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    user_id = (
        await session.execute(
            text("SELECT user_id FROM sources WHERE id = :id"), {"id": added["source_id"]}
        )
    ).scalar_one()

    web.bodies["substack.com/api/v1/user/writer/public_profile"] = (
        b'{"handle": "writer", "primaryPublication": {"subdomain": "writersdesk"}}'
    )
    web.bodies["writersdesk.substack.com"] = feed(("one", "First post"), generator="Substack")
    web.bodies["writersdesk.substack.com/api/v1/archive"] = (
        b'{"posts": [{"slug": "one", "audience": "everyone"}]}'
    )
    async with web.client() as http:
        (result,) = await refresh_profile_sources(
            database.session_factory, user_id=user_id, profile_id=paper, plugins=plugins, http=http
        )
    assert (result.status, result.items_seen) == ("ok", 1)
    assert await _titles(session, user_id) == ["First post"]
    # The profile page was never read as a feed.
    assert "substack.com" in web.requests and "writersdesk.substack.com" in web.requests
