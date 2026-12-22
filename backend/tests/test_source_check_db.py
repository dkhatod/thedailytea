"""A pasted link is checked before it is kept: the first fetch has to read it.

Drives the real API, the job queue, the worker's `work_tick` and the real RSS
plugin; only the network is faked (`FakeWeb`). The check runs through the worker
(the API never fetches, ADR-0009), so each test runs the request and the worker
together. Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import asyncio

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.services.sources import check_failure
from app.worker import work_tick
from tests.feeds import FakeWeb, feed, sign_up

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("pin_press_clock")]


@pytest.fixture()
def worker_alive(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _alive(*_args: object, **_kwargs: object) -> bool:
        return True

    monkeypatch.setattr("app.services.sources.worker_is_alive", _alive)


async def _post_with_worker(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    route: str,
    body: dict,
) -> httpx.Response:
    """Send an add request and run the worker until it is answered."""
    request = asyncio.create_task(api.post(route, json=body))
    async with web.client() as http:
        for _ in range(80):
            await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
            if request.done():
                break
            await asyncio.sleep(0.1)
    return await asyncio.wait_for(request, timeout=10)


async def _names(api: httpx.AsyncClient) -> list[str]:
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    return [s["name"] for s in (await api.get(f"/v1/profiles/{paper}/sources")).json()]


@pytest.mark.usefixtures("worker_alive")
async def test_a_link_that_reads_as_a_feed_is_kept_and_already_fetched(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)
    web.bodies["feeds.example"] = feed(("one", "First post"))

    r = await _post_with_worker(
        api, database, web, plugins, "/v1/sources/feed", {"url": "https://feeds.example/rss"}
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is True

    paper = (await api.get("/v1/profiles/default")).json()["id"]
    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert [(s["name"], s["health"], s["last_run_status"]) for s in listed] == [
        ("feeds", "ok", "ok")
    ]
    assert listed[0]["last_run_items"] == 1


@pytest.mark.usefixtures("worker_alive")
async def test_a_web_page_that_is_not_a_feed_is_refused_and_not_kept(
    api: httpx.AsyncClient,
    session: AsyncSession,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)
    web.bodies["pages.example"] = b"<html><body><h1>My league</h1></body></html>"

    r = await _post_with_worker(
        api, database, web, plugins, "/v1/sources/feed", {"url": "https://pages.example/teams"}
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "unsupported_source"
    assert await _names(api) == []
    # Removed, not deleted: the run that explains why is still on record.
    row = await session.execute(
        text(
            "SELECT archived_at IS NOT NULL FROM sources"
            " WHERE config->>'url' LIKE '%pages.example%'"
        )
    )
    assert row.scalar_one() is True


HEADLINES_ONLY = (
    b"<?xml version='1.0'?><rss version='2.0'><channel><title>Headlines</title>"
    b"<link>https://headlines.example</link>"
    b"<item><title>A story</title><link>https://headlines.example/1</link>"
    b"<guid>1</guid><description>Comments</description></item>"
    b"<item><title>Another</title><link>https://headlines.example/2</link>"
    b"<guid>2</guid><description>Comments</description></item>"
    b"</channel></rss>"
)


@pytest.mark.usefixtures("worker_alive")
async def test_a_feed_of_headlines_and_links_is_refused_because_it_would_add_nothing(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """Hacker News is like this: a title and a link per entry, no article text.

    The paper prints whole articles only (ADR-0010), so the plugin drops every
    entry. The feed parses fine, which is not the same as it being usable.
    """
    await sign_up(api, users)
    web.bodies["headlines.example"] = HEADLINES_ONLY

    r = await _post_with_worker(
        api, database, web, plugins, "/v1/sources/feed", {"url": "https://headlines.example/rss"}
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "source_empty"
    assert await _names(api) == []


@pytest.mark.usefixtures("worker_alive")
async def test_an_address_that_cannot_be_reached_is_refused_with_that_reason(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)
    web.bodies["down.example"] = None  # the site answers 500

    r = await _post_with_worker(
        api, database, web, plugins, "/v1/sources/feed", {"url": "https://down.example/rss"}
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "source_unreachable"
    assert await _names(api) == []


@pytest.mark.usefixtures("worker_alive")
async def test_a_catalog_entry_skips_the_check_and_does_not_wait(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    r = await api.post(
        "/v1/sources/substack",
        json={
            "handle_or_url": "https://platformer.news/feed",
            "name": "Platformer",
            "verify": False,
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is False
    jobs = await session.execute(
        text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
    )
    assert jobs.scalar_one() == 0


async def test_with_no_live_worker_the_source_is_kept_unchecked_without_waiting(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    r = await api.post("/v1/sources/feed", json={"url": "https://feeds.example/rss"})
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is False
    assert await _names(api) == ["feeds"]
    jobs = await session.execute(
        text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
    )
    assert jobs.scalar_one() == 0  # nothing was queued for a worker that is not there


@pytest.mark.usefixtures("worker_alive")
async def test_a_slow_worker_leaves_the_source_kept_and_unchecked(
    api: httpx.AsyncClient, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.sources.VERIFY_WAIT_S", 0.4)
    await sign_up(api, users)
    r = await api.post("/v1/sources/feed", json={"url": "https://feeds.example/rss"})
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is False
    assert await _names(api) == ["feeds"]


@pytest.mark.usefixtures("worker_alive")
async def test_following_something_already_followed_is_not_checked_again(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    body = {"handle_or_url": "demo", "verify": False}
    assert (await api.post("/v1/sources/substack", json=body)).status_code == 201

    again = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert again.status_code == 201, again.text
    assert again.json()["already_following"] is True
    assert again.json()["checked"] is False
    jobs = await session.execute(
        text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
    )
    assert jobs.scalar_one() == 0


@pytest.mark.parametrize(
    ("run_error", "code"),
    [
        ("parse_error", "unsupported_source"),
        ("schema_violation", "unsupported_source"),
        ("auth_required", "unsupported_source"),
        ("plugin_crash", "unsupported_source"),
        ("not_found", "source_not_found"),
        ("unreachable", "source_unreachable"),
        ("timeout", "source_unreachable"),
        ("rate_limited", "source_unreachable"),
        # A refusal reached the host, so the address is right and the link is
        # what cannot be read (docs/adr/0061).
        ("refused", "unsupported_source"),
        ("something_new", "unsupported_source"),
        (None, "unsupported_source"),
    ],
)
def test_a_failed_first_fetch_is_explained_in_the_users_terms(
    run_error: str | None, code: str
) -> None:
    error = check_failure(run_error)
    assert (error.code, error.http_status) == (code, 422)
