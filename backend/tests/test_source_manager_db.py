"""The source manager: "Fetch now" (#13) and "Remove" (#12), on a real Postgres.

Drives the real API, the job queue, the worker's `work_tick` and the real RSS
plugin. Only the network is faked (`FakeWeb`). "Fetch now" is a request that
waits for the worker, so each test runs the request and the worker together.

Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

import httpx
import pytest

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.services.sources import fetch_source_now
from app.worker import work_tick
from tests.feeds import FakeWeb, feed, sign_up

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("pin_press_clock")]


async def _follow(api: httpx.AsyncClient, users: list[str]) -> tuple[str, str]:
    """A signed-in user who follows `demo`; returns (paper id, source id)."""
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert r.status_code == 201, r.text
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    return paper, r.json()["source_id"]


async def _fetch_now(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    source_id: str,
) -> httpx.Response:
    """Press "Fetch now" and run the worker until the request is answered."""
    request = asyncio.create_task(api.post(f"/v1/sources/{source_id}/fetch"))
    async with web.client() as http:
        for _ in range(40):
            await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
            if request.done():
                break
            await asyncio.sleep(0.1)
    return await asyncio.wait_for(request, timeout=10)


async def _generate(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    paper: str,
) -> None:
    r = await api.post(f"/v1/profiles/{paper}/editions")
    assert r.status_code == 202, r.text
    async with web.client() as http:
        await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)


async def _editions(api: httpx.AsyncClient, paper: str) -> list[dict]:
    return (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"]


async def test_fetch_now_fetches_one_source_and_makes_no_edition(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper, source_id = await _follow(api, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))

    before = (await api.get(f"/v1/profiles/{paper}/sources")).json()[0]
    assert (before["health"], before["last_success_at"]) == ("unknown", None)

    r = await _fetch_now(api, database, web, plugins, source_id)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["finished"] is True
    assert body["source"]["health"] == "ok"
    assert body["source"]["last_run_status"] == "ok"
    assert body["source"]["last_success_at"] is not None

    # Fetching is not generating: no edition exists.
    assert await _editions(api, paper) == []


async def test_a_failed_fetch_reports_its_error_and_keeps_the_last_success(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper, source_id = await _follow(api, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    good = (await _fetch_now(api, database, web, plugins, source_id)).json()["source"]

    web.bodies["demo.substack.com"] = None  # the site answers 500
    r = await _fetch_now(api, database, web, plugins, source_id)
    assert r.status_code == 200, r.text
    source = r.json()["source"]
    assert source["health"] == "degraded"
    assert source["last_run_status"] == "failed"
    # The kind says whose problem it is; the detail says what the host answered,
    # so the card can name it instead of guessing (docs/plugins.md).
    assert (source["last_run_error"], source["last_run_error_detail"]) == (
        "unreachable",
        "http 500",
    )
    # The failure does not erase when it last worked.
    assert source["last_success_at"] == good["last_success_at"]

    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()[0]
    assert listed["last_success_at"] == good["last_success_at"]
    assert listed["last_run_error_detail"] == "http 500"


async def test_fetch_now_answers_unfinished_when_the_worker_is_slow(
    session,
    api: httpx.AsyncClient,
    users: list[str],
) -> None:
    user_id = await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    source_id = r.json()["source_id"]
    result = await fetch_source_now(
        session, user_id=user_id, source_id=uuid.UUID(source_id), now=datetime.now(UTC), wait_s=0.5
    )
    assert result.finished is False


async def test_removing_a_source_keeps_past_editions_and_leaves_the_next_without_it(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper, source_id = await _follow(api, users)
    web.bodies["demo.substack.com"] = feed(("two", "Second post"), ("one", "First post"))
    # A manual compose prints the pool as it stands (refreshing on every
    # manual compose was measured away, 2026-12-02): fetch first, as the
    # reader's Fetch-now button does, then generate.
    fetched = await _fetch_now(api, database, web, plugins, source_id)
    assert fetched.status_code == 200, fetched.text
    await _generate(api, database, web, plugins, paper)
    first = (await _editions(api, paper))[0]
    before = (await api.get(f"/v1/editions/{first['id']}")).json()
    assert before["items"]

    r = await api.delete(f"/v1/sources/{source_id}")
    assert r.status_code == 204, r.text
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []

    # A new post is published, but the source is no longer followed.
    web.bodies["demo.substack.com"] = feed(
        ("three", "Third post"), ("two", "Second post"), ("one", "First post")
    )
    await _generate(api, database, web, plugins, paper)
    for edition in await _editions(api, paper):
        detail = (await api.get(f"/v1/editions/{edition['id']}")).json()
        if edition["id"] != first["id"]:
            assert "Third post" not in [item["title"] for item in detail["items"]]

    # The edition made before the removal is exactly as it was.
    after = (await api.get(f"/v1/editions/{first['id']}")).json()
    assert after["items"] == before["items"]
    assert after["frozen_sources"] == before["frozen_sources"]


async def test_following_a_removed_source_again_brings_it_back(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    paper, source_id = await _follow(api, users)
    assert (await api.delete(f"/v1/sources/{source_id}")).status_code == 204

    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert r.status_code == 201, r.text
    assert r.json()["source_id"] == source_id
    assert r.json()["already_following"] is False  # it was removed: a fresh follow
    again = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert again.json()["already_following"] is True
    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert [s["id"] for s in listed] == [source_id]


async def test_another_users_source_cannot_be_removed_or_fetched(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    _, source_id = await _follow(api, users)
    await api.post("/v1/logout")
    await sign_up(api, users)

    assert (await api.delete(f"/v1/sources/{source_id}")).status_code == 404
    assert (await api.post(f"/v1/sources/{source_id}/fetch")).status_code == 404


async def test_a_removed_source_cannot_be_fetched(api: httpx.AsyncClient, users: list[str]) -> None:
    _, source_id = await _follow(api, users)
    assert (await api.delete(f"/v1/sources/{source_id}")).status_code == 204
    assert (await api.post(f"/v1/sources/{source_id}/fetch")).status_code == 404
    assert (await api.delete(f"/v1/sources/{source_id}")).status_code == 404


async def test_a_feed_link_is_followed_and_shown_with_its_site_name(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    r = await api.post("/v1/sources/feed", json={"url": "https://hnrss.org/frontpage"})
    assert r.status_code == 201, r.text
    assert r.json()["feed_url"] == "https://hnrss.org/frontpage"
    assert r.json()["created"] is True

    again = await api.post("/v1/sources/feed", json={"url": "hnrss.org/frontpage"})
    assert (again.json()["source_id"], again.json()["created"]) == (r.json()["source_id"], False)

    bad = await api.post("/v1/sources/feed", json={"url": "ftp://example.com/feed"})
    assert bad.status_code == 422


async def test_a_substack_can_be_followed_under_a_chosen_name(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    r = await api.post(
        "/v1/sources/substack",
        json={"handle_or_url": "https://platformer.news/feed", "name": "Platformer"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["name"] == "Platformer"
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert [s["name"] for s in listed] == ["Platformer"]


async def test_a_new_source_carries_the_tag_of_where_it_came_from(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """A section filters by tags, so a source needs one before the reader names
    a channel. The default is where it came from and what it carries, and the
    reader can drop either."""
    await sign_up(api, users)
    await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    await api.post("/v1/sources/feed", json={"url": "https://hnrss.org/frontpage"})
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    by_name = {s["name"]: s for s in listed}
    # Where it came from, then the kind it carries (ADR-0046 kept kinds as a
    # vocabulary; a source's kind is a tag, so a section routes by it).
    assert by_name["demo"]["tags"] == ["substack", "article"]
    assert by_name["hnrss"]["tags"] == ["feed", "article"]

    # The default is a channel like any other: the reader can replace it.
    feed_id = by_name["hnrss"]["id"]
    replaced = await api.put(f"/v1/sources/{feed_id}/tags", json={"tags": ["tech"]})
    assert replaced.status_code == 200, replaced.text
    again = {s["name"]: s["tags"] for s in (await api.get(f"/v1/profiles/{paper}/sources")).json()}
    assert again["hnrss"] == ["tech"]


async def test_tags_given_while_adding_replace_the_default(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    """The reader names the channel as they add, in the same breath as the link.

    Names are trimmed and deduplicated as on the tags endpoint. Their words
    replace the default *origin* tag rather than sitting beside it — but the kind
    the plugin emits stays, because that is a fact about the source and it is what
    routes a section to articles or events (ADR-0046 §3).
    """
    await sign_up(api, users)
    r = await api.post(
        "/v1/sources/feed",
        json={
            "url": "https://example.com/feed",
            "tags": [" Tech ", "tech", "  "],
            "verify": False,
        },
    )
    assert r.status_code == 201, r.text
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    listed = (await api.get(f"/v1/profiles/{paper}/sources")).json()
    assert [s["tags"] for s in listed] == [["Tech", "article"]]

    too_long = await api.post(
        "/v1/sources/feed",
        json={"url": "https://x.example/feed", "tags": ["a" * 41], "verify": False},
    )
    assert too_long.status_code == 422
    assert too_long.json()["code"] == "invalid_channel"


async def test_the_starter_catalog_carries_a_description_for_each_card(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    catalog = (await api.get("/v1/onboarding/catalog")).json()
    assert len(catalog) > 6
    assert all(entry["description"] for entry in catalog)


async def test_a_link_to_a_platform_with_no_plugin_is_refused_by_the_api(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    for route, body in (
        ("/v1/sources/feed", {"url": "https://www.youtube.com/@someone"}),
        ("/v1/sources/substack", {"handle_or_url": "https://vimeo.com/123"}),
    ):
        r = await api.post(route, json=body)
        assert r.status_code == 422, r.text
        assert r.json()["code"] == "no_plugin"
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    assert (await api.get(f"/v1/profiles/{paper}/sources")).json() == []
