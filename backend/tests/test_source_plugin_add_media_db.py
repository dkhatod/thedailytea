"""YouTube and Google News sources added through the plugin API (slow; needs Postgres).

The all_events/AniList adds and the worker harness live in
`test_source_plugin_add_db`; only the small shared harness is repeated here.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from app.db import Database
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


def fake_render() -> Any:
    """A stand-in RenderService: these plugins never render a page."""

    async def render(url: str) -> RenderedPage:
        return RenderedPage(html="<html><body></body></html>", final_url=url, status=200)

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
    request = asyncio.create_task(api.post("/v1/sources/plugin", json=body))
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
        api,
        database,
        web,
        plugins,
        fake_render(),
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
            (
                await session.execute(
                    text(
                        "SELECT v.type, v.payload FROM item_versions v"
                        " JOIN items i ON i.id = v.item_id"
                        " WHERE i.source_id = :s"
                    ),
                    {"s": source_id},
                )
            )
            .mappings()
            .all()
        )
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
        api,
        database,
        web,
        plugins,
        fake_render(),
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
    from sqlalchemy import text
    from email.utils import format_datetime
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "google_news" / "search.xml"
    recorded = fixture.read_text("utf-8")
    now = format_datetime(datetime.now(UTC), usegmt=True)
    fresh = re.sub(r"<pubDate>[^<]*</pubDate>", f"<pubDate>{now}</pubDate>", recorded)
    web.bodies["news.google.com"] = fresh.encode()
    await sign_up(api, users)

    r = await _post_with_worker(
        api,
        database,
        web,
        plugins,
        fake_render(),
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
    # New papers default to the curated composer (migration 0042), whose detail deliberately
    # carries no item text (ADR-0090/0089 §7). This case asserts the legacy summary line.
    async with database.session_factory() as session:
        await session.execute(
            text("UPDATE profiles SET composer = 'legacy' WHERE id = :p"), {"p": paper}
        )
        await session.commit()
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
