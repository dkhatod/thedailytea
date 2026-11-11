"""Add a Substack and refresh a paper's sources, against a real Postgres.

Drives the real API (ASGI), the real ingest service, the real RSS plugin and
the real fetch-layer guard. Only the network is faked: see `tests.feeds`.
Fixtures (`api`, `users`, `web`, `plugins`) are in `conftest.py`.

Marked `slow`: composite foreign keys, the total config-hash index and
`ON CONFLICT` are Postgres behaviour (docs/testing-and-deployment.md §1).
"""

from __future__ import annotations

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

    async with web.client() as http:
        results = await refresh_profile_sources(
            database.session_factory,
            user_id=user_id,
            profile_id=paper,
            plugins=plugins,
            http=http,
            deadline_s=1.0,
        )
    assert [r.status for r in results] == ["ok"]
    assert await _titles(session, user_id) == ["Fast post"]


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
