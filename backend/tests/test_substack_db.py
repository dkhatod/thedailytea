"""Add a Substack and refresh a paper's sources, against a real Postgres.

Drives the real API (ASGI), the real ingest service, the real RSS plugin and
the real fetch-layer guard. Only the network is faked: an `httpx.MockTransport`
serves feeds and a fake resolver answers DNS.

Marked `slow`: composite foreign keys, the total config-hash index and
`ON CONFLICT` are Postgres behaviour (docs/testing-and-deployment.md §1).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.fetch import build_client
from app.main import create_app
from app.plugins.host import LoadedPlugin, PluginHost
from app.services.refresh import refresh_profile_sources
from tests.support import TEST_PASSWORD, app_settings

pytestmark = pytest.mark.slow

REPO_ROOT = Path(__file__).resolve().parents[2]
PUBLIC = "93.184.215.14"


# A fixed clock for feed timestamps. Each post's publish time depends only on
# its slug, never on its position in the feed: a real feed does not re-date old
# posts when a new one is added, and a changed date is a real content change.
_BASE = dt.datetime.now(dt.UTC).replace(microsecond=0)
_PUBLISHED: dict[str, dt.datetime] = {}


def _published(slug: str) -> dt.datetime:
    return _PUBLISHED.setdefault(slug, _BASE - dt.timedelta(hours=len(_PUBLISHED) + 1))


def _feed(*posts: tuple[str, str]) -> bytes:
    """An RSS document with `(slug, title)` posts, each with a stable, recent date."""
    items = "".join(
        f"<item><title>{title}</title>"
        f"<link>https://demo.substack.com/p/{slug}</link>"
        f"<guid isPermaLink='false'>{slug}</guid>"
        f"<pubDate>{_published(slug).strftime('%a, %d %b %Y %H:%M:%S GMT')}</pubDate>"
        "</item>"
        for slug, title in posts
    )
    return f"<rss version='2.0'><channel><title>Demo</title>{items}</channel></rss>".encode()


class FakeWeb:
    """One feed body per host. `None` answers 500; `"hang"` never answers."""

    def __init__(self) -> None:
        self.bodies: dict[str, bytes | str | None] = {}

    async def handler(self, request: httpx.Request) -> httpx.Response:
        body = self.bodies.get(request.url.host)
        if body == "hang":
            await asyncio.sleep(60)
        if not isinstance(body, bytes):
            return httpx.Response(500)
        return httpx.Response(200, content=body)

    async def resolve(self, host: str, port: int) -> list[str]:
        return [PUBLIC]

    def client(self) -> httpx.AsyncClient:
        return build_client(inner=httpx.MockTransport(self.handler), resolver=self.resolve)


@pytest.fixture()
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture(scope="module")
def plugins() -> dict[str, LoadedPlugin]:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    return {p.manifest.id: p for p in loaded}


@pytest.fixture()
async def api(database: Database) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    await app.state.engine.dispose()


@pytest.fixture()
async def users(session: AsyncSession) -> AsyncIterator[list[str]]:
    """Usernames created through the API; every row they own is purged after."""
    names: list[str] = []
    yield names
    for name in names:
        await _purge(session, name)
    await session.commit()


_OWNED_TABLES = (
    "item_versions",
    "items",
    "source_runs",
    "profile_sources",
    "profiles",
    "sources",
    "sessions",
)


async def _purge(session: AsyncSession, username: str) -> None:
    row = await session.execute(text("SELECT id FROM users WHERE username = :u"), {"u": username})
    uid = row.scalar_one_or_none()
    if uid is None:
        return
    for table in _OWNED_TABLES:
        sql = f"DELETE FROM {table} WHERE user_id = :id"  # noqa: S608 - fixed table names
        await session.execute(text(sql), {"id": uid})
    await session.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})


async def _sign_up(api: httpx.AsyncClient, users: list[str]) -> uuid.UUID:
    name = f"s{uuid.uuid4().hex[:12]}"
    users.append(name)
    r = await api.post("/v1/signup", json={"username": name, "password": TEST_PASSWORD})
    assert r.status_code == 201, r.text
    return uuid.UUID(r.json()["id"])


# --- Add a Substack -----------------------------------------------------------


async def test_add_substack_links_an_rss_source_to_the_default_paper(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await _sign_up(api, users)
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
    assert sources[0]["plugin_id"] == "rss"
    assert sources[0]["feed_url"] == "https://demo.substack.com/feed"
    assert sources[0]["health"] == "unknown"
    assert sources[0]["last_run_status"] is None


async def test_following_the_same_substack_twice_reuses_the_source(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await _sign_up(api, users)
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
    await _sign_up(api, users)
    a = (await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})).json()
    b = (
        await api.post("/v1/sources/substack", json={"handle_or_url": "https://www.demo.com"})
    ).json()
    assert a["alias"] == "demo"
    assert b["alias"] == "demo-2"


async def test_invalid_substack_is_a_422_problem(api: httpx.AsyncClient, users: list[str]) -> None:
    await _sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "not a handle!"})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "invalid_source"


async def test_routes_need_a_session(api: httpx.AsyncClient) -> None:
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert r.status_code == 401
    assert (await api.get("/v1/profiles/default")).status_code == 401


async def test_another_users_paper_is_404(api: httpx.AsyncClient, users: list[str]) -> None:
    await _sign_up(api, users)
    theirs = (await api.get("/v1/profiles/default")).json()["id"]
    api.cookies.clear()
    await _sign_up(api, users)
    assert (await api.get(f"/v1/profiles/{theirs}/sources")).status_code == 404
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo", "profile_id": theirs})
    assert r.status_code == 404


async def test_cross_origin_post_is_refused(api: httpx.AsyncClient, users: list[str]) -> None:
    await _sign_up(api, users)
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
    user_id = await _sign_up(api, users)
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
    web.bodies["demo.substack.com"] = _feed(("two", "Second post"), ("one", "First post"))

    async with web.client() as http:
        (result,) = await refresh_profile_sources(
            database.session_factory, user_id=user_id, profile_id=paper, plugins=plugins, http=http
        )
    assert (result.status, result.items_seen, result.items_new) == ("ok", 2, 2)
    assert await _titles(session, user_id) == ["First post", "Second post"]

    # Unchanged content writes no new version; a new post writes one.
    web.bodies["demo.substack.com"] = _feed(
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
    web.bodies["good.substack.com"] = _feed(("ok", "Good post"))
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
    web.bodies["fast.substack.com"] = _feed(("ok", "Fast post"))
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
