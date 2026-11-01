"""A configured plugin source (all_events) is added with its city validated
against the plugin's config schema, then checked by one worker fetch.

Same harness as `test_source_check_db.py`: real API, job queue, the worker's
`work_tick` and the real plugins. The network is faked and so is the stealth
render: `work_tick` takes a render object, and the plugin never touches
`ctx.http`. Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from app.db import Database
from app.fetch.render import RenderError
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import RenderedPage
from app.services.plugins import record_loaded_plugins
from app.worker import work_tick
from tests.feeds import FakeWeb, sign_up

pytestmark = pytest.mark.slow


@pytest.fixture()
async def catalog(session, plugins: dict[str, LoadedPlugin]):
    """What the worker writes at start-up, so the API can find the schemas.

    The test database is otherwise empty, and CI's is fresh: without this
    the add answers 503 `settings_unavailable` (a local database seeded by
    an earlier run hides the gap).
    """
    await record_loaded_plugins(session, (p.manifest for p in plugins.values()))
    await session.commit()
    yield

LISTING = """
<html><body>
<li data-link="https://allevents.in/blacksburg/first/1" data-eid="1"
    class="event-card event-card-link">
  <div class="date">Fri, 06 Nov \u2022 10:00 AM</div>
  <a href="https://allevents.in/blacksburg/first/1"><h3>First event</h3></a>
  <div class="location">Hall, Blacksburg</div>
</li>
<li data-link="https://allevents.in/blacksburg/second/2" data-eid="2"
    class="event-card event-card-link">
  <div class="date">Sat, 07 Nov \u2022 05:00 PM</div>
  <a href="https://allevents.in/blacksburg/second/2"><h3>Second event</h3></a>
  <div class="location">Yard, Blacksburg</div>
</li>
</body></html>
"""


def fake_render(html: str | None = None, error: RenderError | None = None) -> Any:
    """A stand-in for the worker's RenderService: `work_tick` reads `.render`."""

    async def render(url: str) -> RenderedPage:
        if error is not None:
            raise error
        return RenderedPage(html=html or LISTING, final_url=url, status=200)

    return SimpleNamespace(render=render)


@pytest.fixture()
def worker_alive(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _alive(_: object) -> bool:
        return True

    monkeypatch.setattr("app.services.sources.worker_is_alive", _alive)


async def _post_with_worker(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    render: Any,
    body: dict,
) -> httpx.Response:
    """Send the add request and run the worker until it is answered."""
    request = asyncio.create_task(
        api.post("/v1/sources/plugin", json=body)
    )
    async with web.client() as http:
        for _ in range(80):
            await work_tick(
                database.session_factory, "test-worker", plugins=plugins, http=http, render=render
            )
            if request.done():
                break
            await asyncio.sleep(0.1)
    return await asyncio.wait_for(request, timeout=10)


async def _listed(api: httpx.AsyncClient) -> list[dict]:
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    return (await api.get(f"/v1/profiles/{paper}/sources")).json()


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_valid_city_is_added_and_fetched(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {"plugin_id": "all_events", "config": {"city": "blacksburg"}, "name": "Blacksburg"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["checked"] is True
    assert body["feed_url"] is None

    listed = await _listed(api)
    assert [(s["name"], s["plugin_id"], s["health"], s["last_run_items"]) for s in listed] == [
        ("Blacksburg", "all_events", "ok", 2)
    ]


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_an_invalid_city_is_refused_and_not_kept(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {"plugin_id": "all_events", "config": {"city": "Black Burg!"}, "name": "Black Burg!"},
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "invalid_config"
    assert r.json()["errors"] == [{"field": "city", "code": "pattern"}]
    assert await _listed(api) == []


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_plugin_without_a_recorded_schema_is_not_a_404_blind_spot(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {"plugin_id": "no_such_plugin", "config": {}, "name": "Nope"},
    )
    assert r.status_code == 503, r.text
    assert r.json()["code"] == "settings_unavailable"
    assert await _listed(api) == []


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_city_the_worker_cannot_read_is_removed_with_its_reason(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)

    render = fake_render(error=RenderError("unreachable", "render timed out"))
    r = await _post_with_worker(
        api, database, web, plugins, render,
        {"plugin_id": "all_events", "config": {"city": "blacksburg"}, "name": "Blacksburg"},
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "source_unreachable"
    assert await _listed(api) == []


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_following_the_same_city_twice_reuses_the_source(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)
    body = {"plugin_id": "all_events", "config": {"city": "blacksburg"}, "name": "Blacksburg"}

    first = await _post_with_worker(api, database, web, plugins, fake_render(), body)
    assert first.status_code == 201, first.text

    # A second follow skips the check: nothing new to fetch.
    second = await _post_with_worker(api, database, web, plugins, fake_render(), body)
    assert second.status_code == 201, second.text
    assert second.json() == {
        **first.json(),
        "created": False,
        "checked": False,
        "already_following": True,
    }

    listed = await _listed(api)
    assert [s["name"] for s in listed] == ["Blacksburg"]


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_verify_false_keeps_the_source_unchecked(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {
            "plugin_id": "all_events",
            "config": {"city": "blacksburg"},
            "name": "Blacksburg",
            "verify": False,
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is False

    listed = await _listed(api)
    assert [(s["name"], s["health"]) for s in listed] == [("Blacksburg", "unknown")]


async def test_the_plugin_catalog_answers_the_setup_card(
    api: httpx.AsyncClient, users: list[str], catalog, plugins: dict[str, LoadedPlugin]
) -> None:
    await sign_up(api, users)
    r = await api.get("/v1/plugins/all_events")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["id"] == "all_events"
    assert body["name"] == plugins["all_events"].manifest.name
    assert body["version"] == plugins["all_events"].manifest.version
    props = body["config_schema"]["properties"]
    assert props["city"]["readOnly"] is True
    assert props["window"]["enum"] == ["all", "today"]
    assert props["limit"]["default"] == 50


async def test_an_unknown_plugin_is_a_404(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    r = await api.get("/v1/plugins/never_loaded")
    assert r.status_code == 404
    assert r.json()["code"] == "plugin_unknown"


async def test_the_plugin_catalog_needs_a_login(api: httpx.AsyncClient) -> None:
    r = await api.get("/v1/plugins/all_events")
    assert r.status_code == 401
