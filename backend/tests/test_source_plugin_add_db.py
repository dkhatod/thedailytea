"""A configured plugin source (all_events) is added with its city validated
against the plugin's config schema, then checked by one worker fetch.

Same harness as `test_source_check_db.py`: real API, job queue, the worker's
`work_tick` and the real plugins. The network is faked and so is the stealth
render: `work_tick` takes a render object, and the plugin never touches
`ctx.http`. Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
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
    # The source arrives with the tag of where it came from, so a section can
    # filter by it before the reader names a channel.
    assert listed[0]["tags"] == ["all_events", "event"]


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
async def test_an_unknown_plugin_is_a_404_not_a_settings_error(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """One meaning, one code: the add route says 404 `plugin_unknown`, the same
    answer the catalog read gives for a plugin that is not loaded. 503 means
    "the worker has not written the catalog yet", which is a different fact."""
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {"plugin_id": "no_such_plugin", "config": {}, "name": "Nope"},
    )
    assert r.status_code == 404, r.text
    assert r.json()["code"] == "plugin_unknown"
    assert await _listed(api) == []


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_quiet_day_with_the_today_window_keeps_the_source(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """Review finding 1: an events window may legitimately hold nothing. The
    first fetch is fine with no items, so the source is kept — the RSS
    "no print-ready article" refusal must not delete a quiet city."""
    await sign_up(api, users)

    # Keep the fixture away from today even when the calendar reaches Nov 6.
    future = datetime.now(UTC) + timedelta(days=4)
    later = future + timedelta(days=1)
    listing = LISTING.replace("Fri, 06 Nov", future.strftime("%a, %d %b")).replace(
        "Sat, 07 Nov", later.strftime("%a, %d %b")
    )
    r = await _post_with_worker(
        api, database, web, plugins, fake_render(listing),
        {
            "plugin_id": "all_events",
            "config": {"city": "blacksburg", "window": "today"},
            "name": "Blacksburg",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is True

    listed = await _listed(api)
    assert [(s["name"], s["health"], s["last_run_items"]) for s in listed] == [
        ("Blacksburg", "ok", 0)
    ]


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_creation_stores_the_schema_defaults_explicitly(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """Review finding 13: one home for a default. The stored config is
    explicit, so the settings card shows a real value and the plugin's own
    fallback only serves rows written before this rule."""
    await sign_up(api, users)
    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {"plugin_id": "all_events", "config": {"city": "blacksburg"}, "name": "Blacksburg"},
    )
    assert r.status_code == 201, r.text
    source_id = r.json()["source_id"]

    settings = await api.get(f"/v1/sources/{source_id}/settings")
    assert settings.status_code == 200, settings.text
    config = settings.json()["config"]
    assert (config["window"], config["limit"], config["timezone"]) == ("all", 50, "UTC")


async def test_the_verify_wait_follows_the_plugins_own_budget(
    session, catalog, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    """Review finding 17: a walled render costs more than a feed read, and the
    manifest states the bound. The wait must exceed the old fixed 25s."""
    from app.services.plugins import plugin_timeout_s

    budget = await plugin_timeout_s(session, "all_events")
    assert budget is not None
    assert budget == float(plugins["all_events"].manifest.timeout_s)
    assert budget > 25.0


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_city_the_site_did_not_answer_for_is_kept_to_retry(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """ADR-0046: "the site did not answer" is not "the link is wrong". A plugin
    source is kept, unchecked and failing, and fetched again later."""
    await sign_up(api, users)

    render = fake_render(error=RenderError("unreachable", "render timed out"))
    r = await _post_with_worker(
        api, database, web, plugins, render,
        {"plugin_id": "all_events", "config": {"city": "blacksburg"}, "name": "Blacksburg"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is False
    listed = await _listed(api)
    assert [(s["name"], s["last_run_status"], s["last_run_error"]) for s in listed] == [
        ("Blacksburg", "failed", "unreachable")
    ]


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_city_page_the_site_refuses_is_still_refused(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """A page the site will not give up is not a quiet day: `not_found` refuses
    the add and leaves nothing behind. (A page that reads and lists no events is
    a different answer, and it is kept — see the test below.)"""
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(error=RenderError("not_found", "no such city")),
        {"plugin_id": "all_events", "config": {"city": "blacksburg"}, "name": "Blacksburg"},
    )
    assert r.status_code == 422, r.text
    # The code names what went wrong for the reader: the page was not found.
    assert r.json()["code"] == "source_not_found"
    assert await _listed(api) == []


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_quiet_city_day_is_kept_not_refused(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """`allow_empty`: a configured plugin source whose first fetch legitimately
    holds nothing — an events listing with no events today — is kept. Refusing it
    would make a quiet city impossible to follow, and the next fetch would find
    the events it has."""
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(html="<html><body>No events.</body></html>"),
        {"plugin_id": "all_events", "config": {"city": "blacksburg"}, "name": "Blacksburg"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is True
    assert [(s["name"], s["last_run_status"], s["last_run_error"]) for s in await _listed(api)] == [
        ("Blacksburg", "ok", None)
    ]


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
    """One route, one model: the list carries what the setup card needs."""
    await sign_up(api, users)
    r = await api.get("/v1/plugins")
    assert r.status_code == 200, r.text
    rows = r.json()
    body = next(row for row in rows if row["id"] == "all_events")
    assert body["name"] == plugins["all_events"].manifest.name
    assert body["version"] == plugins["all_events"].manifest.version
    assert body["timeout_s"] == 180
    props = body["config_schema"]["properties"]
    assert props["city"]["readOnly"] is True
    assert props["window"]["enum"] == ["all", "today"]
    assert props["limit"]["default"] == 50
    assert props["timezone"]["default"] == "UTC"


async def test_the_plugin_catalog_needs_a_login(api: httpx.AsyncClient) -> None:
    r = await api.get("/v1/plugins")
    assert r.status_code == 401


def _anilist_answer() -> bytes:
    """One answer for every AniList query: each query reads only its own key.

    `FakeWeb` serves one body per host and path, and AniList is one endpoint.
    Times are relative to the real clock, because the worker's `ctx.now` is.
    """
    import json
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)

    def at(*, days: int) -> int:
        return int((now + timedelta(days=days)).timestamp())

    def show(media_id: int, title: str) -> dict:
        return {
            "id": media_id,
            "isAdult": False,
            "episodes": 12,
            "siteUrl": f"https://anilist.co/anime/{media_id}",
            "title": {"english": title, "romaji": title},
            "coverImage": {"large": f"https://s4.anilist.co/cover/{media_id}.jpg"},
        }

    data = {
        "MediaListCollection": {
            "lists": [{"entries": [{"progress": 4, "media": {"id": 1, "isAdult": False}}]}]
        },
        "Page": {
            "pageInfo": {"hasNextPage": False},
            "airingSchedules": [
                {"episode": 5, "airingAt": at(days=-1), "media": show(1, "Frieren")},
                {"episode": 6, "airingAt": at(days=2), "media": show(1, "Frieren")},
            ],
            "media": [
                {**show(7, "Trending show"), "description": "<p>Everyone is watching it.</p>"},
            ],
        },
    }
    return json.dumps({"data": data}).encode()


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_an_anilist_user_is_added_and_prints_in_the_paper(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """ADR-0045 end to end: add by username, check it, generate, read the paper.

    The default layout prints all three parts: a new episode, the day's
    "coming up" box and a trending title.
    """
    await sign_up(api, users)
    web.bodies["graphql.anilist.co"] = _anilist_answer()

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {"plugin_id": "anilist", "config": {"username": "reader"}, "name": "AniList · reader"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is True
    listed = await _listed(api)
    assert [(s["plugin_id"], s["health"], s["last_run_items"]) for s in listed] == [
        ("anilist", "ok", 3)
    ]
    # The settings the add did not name are stored with their defaults.
    source_id = listed[0]["id"]
    settings = (await api.get(f"/v1/sources/{source_id}/settings")).json()
    assert settings["config"]["upcoming_days"] == 7
    assert settings["config"]["trending_manga"] is False

    paper = (await api.get("/v1/profiles/default")).json()["id"]
    r = await api.post(f"/v1/profiles/{paper}/editions")
    assert r.status_code == 202, r.text
    async with web.client() as http:
        await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
    summary = (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"][0]
    edition = (await api.get(f"/v1/editions/{summary['id']}")).json()
    # Distinct items: a front-page teaser and its full story are one item.
    printed = sorted({(item["type"], item["title"]) for item in edition["items"]})
    assert printed == [
        ("article", "Coming up on your list"),
        ("article", "Frieren: Episode 5"),
        ("article", "Trending show"),
    ]


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_youtube_channel_is_added_and_a_key_fills_it_in(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """ADR-0046 end to end: add a channel with no setup, then give it a key.

    Without a key the public feed fills the source; the key is a write-only
    secret (ADR-0014) that the API never returns, and the next fetch reads
    the Data API with it, through the worker.
    """
    import json
    from pathlib import Path

    from sqlalchemy import text

    fixtures = Path(__file__).parent / "fixtures" / "youtube"
    channel = "UCBJycsmduvYEL83R_U4JriQ"
    key = "fake-key-fake-key"  # a placeholder: gitleaks flags key-like values
    await sign_up(api, users)
    web.bodies["www.youtube.com/feeds/videos.xml"] = (fixtures / "channel_feed.xml").read_bytes()

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {
            "plugin_id": "youtube",
            "config": {"url": f"https://www.youtube.com/channel/{channel}"},
            "name": "Marques Brownlee",
        },
    )
    assert r.status_code == 201, r.text
    listed = await _listed(api)
    assert [(s["plugin_id"], s["health"], s["last_run_items"]) for s in listed] == [
        ("youtube", "ok", 3)
    ]
    source_id = listed[0]["id"]

    r = await api.put(
        f"/v1/sources/{source_id}/settings",
        json={
            "config": {"url": f"https://www.youtube.com/channel/{channel}", "limit": 15},
            "secrets": {"api_key": key},
        },
    )
    assert r.status_code == 200, r.text
    assert key not in r.text
    assert r.json()["secrets"] == {"api_key": {"set": True}}
    assert key not in (await api.get(f"/v1/sources/{source_id}/settings")).text

    def resource(video_id: str) -> dict:
        return {
            "id": video_id,
            "snippet": {
                "publishedAt": "2026-11-08T10:00:00Z",
                "channelId": channel,
                "channelTitle": "Marques Brownlee",
                "title": "A video only the API listed",
                "description": "Read through the API.",
                "categoryId": "28",
                "liveBroadcastContent": "none",
            },
            "contentDetails": {"duration": "PT9M5S", "caption": "false"},
            "statistics": {"viewCount": "10", "likeCount": "2", "commentCount": "1"},
        }

    api_root = "www.googleapis.com/youtube/v3"
    web.bodies[f"{api_root}/channels"] = json.dumps(
        {"items": [{"id": channel, "contentDetails": {"relatedPlaylists": {"uploads": "UUx"}}}]}
    ).encode()
    web.bodies[f"{api_root}/playlistItems"] = json.dumps(
        {"items": [{"contentDetails": {"videoId": "APIonly0001"}}]}
    ).encode()
    web.bodies[f"{api_root}/videos"] = json.dumps({"items": [resource("APIonly0001")]}).encode()
    web.bodies[f"{api_root}/videoCategories"] = b'{"items": []}'

    from tests.support import app_settings

    # The worker decrypts the key with the instance's SECRETS_KEY (ADR-0014).
    secrets_key = app_settings().secrets_key.get_secret_value()
    r = await api.post(f"/v1/sources/{source_id}/fetch")
    assert r.status_code in (200, 202), r.text
    async with web.client() as http:
        for _ in range(20):
            await work_tick(
                database.session_factory,
                "test-worker",
                plugins=plugins,
                http=http,
                secrets_key=secrets_key,
            )
    async with database.session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT v.type, v.payload FROM item_versions v JOIN items i ON i.id = v.item_id"
                    " WHERE i.source_id = :s"
                ),
                {"s": source_id},
            )
        ).mappings().all()
    by_id = {row["payload"]["video"]["id"]: row for row in rows}
    assert {row["type"] for row in rows} == {"video"}
    assert "APIonly0001" in by_id, sorted(by_id)
    api_video = by_id["APIonly0001"]["payload"]["video"]
    assert api_video["source"] == "api"
    assert (api_video["duration_s"], api_video["captions"]) == (545, False)
    assert all(key not in json.dumps(row["payload"]) for row in rows)


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_youtube_channel_is_kept_while_youtubes_feed_is_down(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """Found live (2026-11-09): the add was refused during one of the feed's
    outages, and the message said to add an API key, which only a kept source
    can take. Now the source is kept, retrying, and its Settings take the key."""
    await sign_up(api, users)
    # No body for the feed: FakeWeb answers 500, which the plugin reads as
    # `unreachable`, the same as the feed's 404 outages.
    channel = "UCBJycsmduvYEL83R_U4JriQ"
    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {
            "plugin_id": "youtube",
            "config": {"url": f"https://www.youtube.com/channel/{channel}"},
            "name": "Marques Brownlee",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is False
    listed = await _listed(api)
    assert [(s["plugin_id"], s["last_run_error"]) for s in listed] == [("youtube", "unreachable")]
    r = await api.put(
        f"/v1/sources/{listed[0]['id']}/settings",
        json={
            "config": {"url": f"https://www.youtube.com/channel/{channel}"},
            "secrets": {"api_key": "fake-key-fake-key"},
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["secrets"] == {"api_key": {"set": True}}


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_google_news_search_is_added_and_its_headlines_print(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """ADR-0078 end to end: add a search through the API, check it, generate,
    and read the headlines with their outlet line in the paper.

    The recorded feed's times are rewritten to now: the paper's window is a
    week, and the recording ages.
    """
    import json
    import re
    from datetime import UTC, datetime
    from email.utils import format_datetime
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "google_news" / "search.xml"
    recorded = fixture.read_text("utf-8")
    now = format_datetime(datetime.now(UTC), usegmt=True)
    fresh = re.sub(r"<pubDate>[^<]*</pubDate>", f"<pubDate>{now}</pubDate>", recorded)
    web.bodies["news.google.com"] = fresh.encode()
    await sign_up(api, users)

    r = await _post_with_worker(
        api, database, web, plugins, fake_render(),
        {
            "plugin_id": "google_news",
            "config": {"feed": "search:climate change"},
            "name": "Google News · climate change",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["checked"] is True
    listed = await _listed(api)
    assert [(s["plugin_id"], s["health"], s["last_run_items"]) for s in listed] == [
        ("google_news", "ok", 3)
    ]
    settings = (await api.get(f"/v1/sources/{listed[0]['id']}/settings")).json()
    assert (settings["config"]["edition"], settings["config"]["limit"]) == ("US:en", 15)

    paper = (await api.get("/v1/profiles/default")).json()["id"]
    r = await api.post(f"/v1/profiles/{paper}/editions")
    assert r.status_code == 202, r.text
    async with web.client() as http:
        await work_tick(database.session_factory, "test-worker", plugins=plugins, http=http)
    summary = (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"][0]
    edition = (await api.get(f"/v1/editions/{summary['id']}")).json()
    titles = {item["title"] for item in edition["items"]}
    assert "Migratory Plight of These Deer Is Spurred by Climate Change" in titles
    deer = next(i for i in edition["items"] if i["title"].startswith("Migratory Plight"))
    assert "From Newser." in json.dumps(deer)
