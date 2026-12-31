"""API preview/search contract: real provider fixtures, no mutation, dynamic capabilities."""

from __future__ import annotations

import json
import shutil
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.tokens import new_session_token
from app.core.source_secrets import encrypt_secrets
from app.core.sources.identity import config_hash, identity_config
from app.db import Database
from app.plugins.host import PluginHost
from app.services.plugin_quality import record_loaded_plugins
from tests.connect_support import Stack, connect, expire_access_token, signed_in
from tests.feeds import feed
from tests.fixtures_app import app_with_client
from tests.support import make_user, sweep_users

pytestmark = pytest.mark.slow
COOKIE = "tdt_session"
REPO = Path(__file__).resolve().parents[2]
FIXTURE_PLUGINS = Path(__file__).resolve().parent / "fixtures" / "plugins"
ANILIST_USERS = (
    Path(__file__).resolve().parent / "fixtures" / "provider_search" / "anilist_users_josh.json"
).read_bytes()
FEED_BYTES = feed(("hello", "Hello Story"), ("second", "Second Story"))
ANILIST_TRENDING = {
    "data": {
        "Page": {
            "media": [
                {
                    "id": 1,
                    "isAdult": False,
                    "siteUrl": "https://anilist.co/anime/1",
                    "title": {"english": "Sample Anime"},
                    "coverImage": {"large": "https://s4.anilist.co/x.jpg", "color": "#fff"},
                    "bannerImage": None,
                    "studios": {"nodes": []},
                    "season": "WINTER",
                    "seasonYear": 2026,
                    "nextAiringEpisode": None,
                    "description": "A sample.",
                }
            ]
        }
    }
}


def _anilist(request: httpx.Request) -> httpx.Response:
    assert request.url.host == "graphql.anilist.co"
    query = json.loads(request.content)["query"]
    if "users(search:" in query:
        return httpx.Response(
            200, content=ANILIST_USERS, headers={"content-type": "application/json"}
        )
    if "MediaListCollection" in query:
        return httpx.Response(200, json={"data": {"MediaListCollection": {"lists": []}}})
    if "TRENDING_DESC" in query:
        return httpx.Response(200, json=ANILIST_TRENDING)
    if "airingSchedules" in query:
        return httpx.Response(200, json={"data": {"Page": {"airingSchedules": [], "pageInfo": {}}}})
    return httpx.Response(500)


class Router:
    def __init__(self, handler: Callable[[httpx.Request], httpx.Response]) -> None:
        self.handler = handler
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.handler(request)


@asynccontextmanager
async def _client(
    database: Database,
    *,
    plugins_dir: Path | None = None,
    handler: Callable[[httpx.Request], httpx.Response] | None = None,
) -> AsyncIterator[tuple[FastAPI, httpx.AsyncClient, Router]]:
    router = Router(handler or (lambda request: httpx.Response(500)))
    async with app_with_client(database) as (app, client):
        if plugins_dir is not None:
            app.state.settings = app.state.settings.model_copy(update={"plugins_dir": plugins_dir})
        app.state.provider_http_factory = lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(router)
        )
        yield app, client, router


async def _auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


async def _seed(
    session: AsyncSession,
    ids: set[str] | None = None,
    *,
    fixture_dir: Path | None = None,
) -> dict[str, Any]:
    loaded, _ = PluginHost(REPO / "plugins").discover()
    plugins = {plugin.manifest.id: plugin for plugin in loaded}
    if fixture_dir is not None:
        extra, _ = PluginHost(fixture_dir).discover()
        plugins.update({plugin.manifest.id: plugin for plugin in extra})
    chosen = [plugin for plugin_id, plugin in plugins.items() if ids is None or plugin_id in ids]
    await record_loaded_plugins(session, (plugin.manifest for plugin in chosen))
    await session.commit()
    return plugins


@pytest.fixture()
async def clean_plugins(session: AsyncSession) -> AsyncIterator[None]:
    yield
    await session.execute(text("DELETE FROM plugins"))
    await session.commit()


async def _insert_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    plugin_id: str,
    schema: dict[str, Any],
    config: dict[str, Any],
    secrets: dict[str, str] | None = None,
) -> None:
    await session.execute(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config, secrets_encrypted, config_hash)"
            " VALUES (:u, :p, :n, CAST(:c AS jsonb), :s, :h)"
        ),
        {
            "u": user_id,
            "p": plugin_id,
            "n": config.get("slug", "source"),
            "c": json.dumps(config),
            "s": encrypt_secrets(secrets or {}, key="k" * 32),
            "h": config_hash(identity_config(plugin_id, schema, config)),
        },
    )
    await session.commit()


async def test_capability_descriptors_and_honest_unsupported_states(
    database: Database, session: AsyncSession, clean_plugins: None
) -> None:
    await _seed(session)
    user_id = await make_user(session)
    async with _client(database) as (_app, client, router):
        await _auth(client, session, user_id)
        plugins_out = await client.get("/v1/plugins")
        assert plugins_out.status_code == 200
        rows = {row["id"]: row for row in plugins_out.json()}
        assert set(rows) >= {
            "substack",
            "youtube",
            "google_news",
            "anilist",
            "all_events",
            "rss",
            "web_recipe",
            "spotify",
        }
        youtube = rows["youtube"]["capabilities"]
        assert youtube["name_search"] == {"mode": "name", "requires": "api_key"}
        assert youtube["url_extract"] is True and youtube["setup_input"] == "handle_or_link"
        assert youtube["identity_keys"] == ["url"]
        assert youtube["preview"] == {"name": True, "url": True}
        spotify = rows["spotify"]["capabilities"]
        assert spotify["connect"] is True and spotify["setup_input"] == "connect"
        assert spotify["name_search"] is None and spotify["url_extract"] is False
        assert rows["web_recipe"]["capabilities"]["setup_input"] == "url"
        assert rows["web_recipe"]["capabilities"]["url_extract"] is False
        for body, code in [
            ({"plugin_id": "youtube", "input": "MrBeast"}, "requires_api_key"),
            ({"plugin_id": "spotify", "input": "radiohead"}, "unsupported"),
            ({"plugin_id": "web_recipe", "input": "Blog"}, "unsupported"),
        ]:
            response = await client.post("/v1/sources/preview", json=body)
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["state"] == "unsupported"
            assert data["available"] is False
            assert data["reason"]["kind"] == "source_preview"
            assert data["reason"]["code"] == code
            assert "setup_input" in data["reason"]["params"]
        missing = await client.post("/v1/sources/preview", json={"plugin_id": "nope", "input": "x"})
        assert missing.status_code == 404
        assert missing.json()["code"] == "plugin_unknown"
        paper = (await client.get("/v1/papers/default")).json()
        sources = (await client.get(f"/v1/papers/{paper['id']}/sources")).json()
        assert sources == []
        assert router.requests == []
    await sweep_users(session, [user_id])


async def test_anilist_name_preview_returns_identity_and_sample_items_from_fixture(
    database: Database, session: AsyncSession, clean_plugins: None
) -> None:
    await _seed(session)
    user_id = await make_user(session)
    async with _client(database, handler=_anilist) as (_app, client, router):
        await _auth(client, session, user_id)
        first = await client.post(
            "/v1/sources/preview", json={"plugin_id": "anilist", "input": "josh", "limit": 2}
        )
        assert first.status_code == 200, first.text
        data = first.json()
        assert data["kind"] == "name" and data["state"] == "ok"
        assert data["plugin_id"] == "anilist" and data["detected_provider"] == "anilist"
        assert data["available"] is True
        assert len(data["matches"]) == 2
        assert data["matches"][0]["plugin_id"] == "anilist"
        assert data["matches"][0]["config"] == {"username": "joshjoshjoshjosh"}
        assert data["config"] == {"username": "joshjoshjoshjosh"}
        assert data["source_name"] == "joshjoshjoshjosh"
        assert data["item_count"] >= 1 and data["items"][0]["title"] == "Sample Anime"
        before = len(router.requests)
        second = await client.post(
            "/v1/sources/preview", json={"plugin_id": "anilist", "input": "josh", "limit": 2}
        )
        assert second.status_code == 200 and second.json() == data
        assert len(router.requests) == before
        paper = (await client.get("/v1/papers/default")).json()
        assert (await client.get(f"/v1/papers/{paper['id']}/sources")).json() == []
    await sweep_users(session, [user_id])


async def test_url_preview_feed_html_and_error_states(
    database: Database, session: AsyncSession, clean_plugins: None
) -> None:
    await _seed(session)
    user_id = await make_user(session)

    def handler(request: httpx.Request) -> httpx.Response:
        host, path = request.url.host, request.url.path
        if host == "demo.substack.com" and path == "/feed":
            return httpx.Response(
                200, content=FEED_BYTES, headers={"content-type": "application/rss+xml"}
            )
        if host == "example.com" and path == "/feed.xml":
            return httpx.Response(
                200, content=FEED_BYTES, headers={"content-type": "application/rss+xml"}
            )
        if host == "example.com" and path == "/multiple":
            html = (
                "<html><head><title>Many</title>"
                '<link rel="alternate" type="application/rss+xml" href="/a.xml">'
                '<link rel="alternate" type="application/atom+xml" href="https://example.com/b.xml">'
                "</head><body></body></html>"
            )
            return httpx.Response(200, text=html, headers={"content-type": "text/html"})
        if host == "example.com" and path == "/plain":
            return httpx.Response(
                200,
                text="<html><head><title>Plain Page</title></head><body>hi</body></html>",
                headers={"content-type": "text/html"},
            )
        if host == "example.com" and path == "/blog":
            cards = "".join(
                '<article class="card"><h2>Story number '
                + str(i)
                + ' headline</h2><a href="/story-'
                + str(i)
                + '">Read the story</a><p>This is a summary paragraph with enough text'
                + " to count as content for story "
                + str(i)
                + ".</p></article>"
                for i in range(1, 5)
            )
            return httpx.Response(
                200,
                text="<html><head><title>Blog Page</title></head><body><main>"
                + cards
                + "</main></body></html>",
                headers={"content-type": "text/html"},
            )
        if host == "example.com" and path == "/forbidden.xml":
            return httpx.Response(403)
        if host == "example.com" and path == "/missing.xml":
            return httpx.Response(404)
        if host == "example.com" and path == "/slow.xml":
            raise httpx.ReadTimeout("slow", request=request)
        if host == "search.example" and path == "/alpha.xml":
            return httpx.Response(
                200, content=FEED_BYTES, headers={"content-type": "application/rss+xml"}
            )
        return httpx.Response(500)

    async with _client(database, handler=handler) as (_app, client, _router):
        await _auth(client, session, user_id)
        substack = await client.post(
            "/v1/sources/preview",
            json={"plugin_id": "substack", "input": "https://demo.substack.com/"},
        )
        assert substack.status_code == 200, substack.text
        sub = substack.json()
        assert sub["state"] == "ok" and sub["plugin_id"] == "substack"
        assert sub["config"] == {"url": "https://demo.substack.com/feed"}
        assert sub["source_name"] == "demo"
        assert sub["item_count"] == 2 and len(sub["items"]) == 2
        assert sub["title"] == "demo"
        feed_preview = await client.post(
            "/v1/sources/preview", json={"input": "https://example.com/feed.xml", "limit": 1}
        )
        assert feed_preview.status_code == 200, feed_preview.text
        generic = feed_preview.json()
        assert generic["state"] == "ok" and generic["plugin_id"] == "rss"
        assert generic["detected_provider"] == "rss"
        assert generic["config"] == {"url": "https://example.com/feed.xml"}
        assert (
            generic["title"] == "Demo" and generic["item_count"] == 2 and len(generic["items"]) == 1
        )
        multi = (
            await client.post("/v1/sources/preview", json={"input": "https://example.com/multiple"})
        ).json()
        assert multi["state"] == "multiple_feeds"
        assert multi["feed_urls"] == ["https://example.com/a.xml", "https://example.com/b.xml"]
        assert multi["available"] is False
        plain = (
            await client.post("/v1/sources/preview", json={"input": "https://example.com/plain"})
        ).json()
        assert plain["state"] == "no_feed" and plain["title"] == "Plain Page"
        recipe = (
            await client.post(
                "/v1/sources/preview", json={"input": "https://example.com/blog", "limit": 3}
            )
        ).json()
        assert recipe["state"] == "ok", recipe
        assert recipe["plugin_id"] == "web_recipe" and recipe["detected_provider"] == "web_recipe"
        assert recipe["config"]["items"] == "article"
        assert recipe["config"]["fields"]["title"] == {"selector": "h2"}
        assert len(recipe["items"]) == 3 and recipe["item_count"] == 4
        assert recipe["items"][0]["title"] == "Story number 1 headline"
        forbidden = (
            await client.post(
                "/v1/sources/preview", json={"input": "https://example.com/forbidden.xml"}
            )
        ).json()
        assert forbidden["state"] == "forbidden"
        missing = (
            await client.post(
                "/v1/sources/preview", json={"input": "https://example.com/missing.xml"}
            )
        ).json()
        assert missing["state"] == "not_found"
        timeout = (
            await client.post("/v1/sources/preview", json={"input": "https://example.com/slow.xml"})
        ).json()
        assert timeout["state"] == "timeout" and timeout["available"] is False
        assert timeout["reason"]["code"] == "timeout"
        paper = (await client.get("/v1/papers/default")).json()
        assert (await client.get(f"/v1/papers/{paper['id']}/sources")).json() == []
    await sweep_users(session, [user_id])


async def test_synthetic_plugin_present_absent_removed_and_host_held_key(
    database: Database, session: AsyncSession, clean_plugins: None, tmp_path: Path
) -> None:
    fixture_dir = tmp_path / "plugins"
    fixture_dir.mkdir()
    for name in (
        "search_demo",
        "keyed_demo",
        "board_demo",
        "required_key_demo",
        "login_demo",
    ):
        shutil.copytree(FIXTURE_PLUGINS / name, fixture_dir / name)
    plugins = await _seed(
        session,
        {
            "search_demo",
            "keyed_demo",
            "board_demo",
            "required_key_demo",
            "login_demo",
            "rss",
        },
        fixture_dir=fixture_dir,
    )
    user_one = await make_user(session)
    user_two = await make_user(session)
    keyed_schema = plugins["keyed_demo"].manifest.config_schema
    assert keyed_schema is not None
    await _insert_source(
        session,
        user_id=user_one,
        plugin_id="keyed_demo",
        schema=keyed_schema,
        config={"slug": "alpha"},
        secrets={"api_key": "top-secret-key-123"},
    )
    seen_headers: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "search.example" and request.url.path in ("/alpha.xml", "/beta.xml"):
            return httpx.Response(
                200, content=FEED_BYTES, headers={"content-type": "application/rss+xml"}
            )
        if request.url.host == "keyed.example" and request.url.path == "/search":
            seen_headers.append(request.headers.get("x-demo-key", ""))
            return httpx.Response(200, json={"ok": True})
        if request.url.host == "keyed.example" and request.url.path == "/alpha.xml":
            return httpx.Response(
                200, content=FEED_BYTES, headers={"content-type": "application/rss+xml"}
            )
        return httpx.Response(500)

    async with _client(database, plugins_dir=fixture_dir, handler=handler) as (
        _app,
        client,
        _router,
    ):
        await _auth(client, session, user_one)
        listed = await client.get("/v1/plugins")
        descriptor = {row["id"]: row["capabilities"] for row in listed.json()}
        assert descriptor["search_demo"]["auth_kind"] == "none"
        assert descriptor["search_demo"]["auth_requirements"] == []
        assert descriptor["keyed_demo"]["auth_kind"] == "optional_key"
        optional_key = descriptor["keyed_demo"]["auth_requirements"][0]
        assert optional_key["kind"] == "optional_key"
        assert optional_key["config_keys"] == ["api_key"]
        assert optional_key["secret"] is True and optional_key["action"] == "save_key"
        assert optional_key["label"] == "Demo API key"
        assert "top-secret-key-123" not in listed.text
        required = descriptor["required_key_demo"]
        assert required["auth_kind"] == "required_key"
        assert required["auth_requirements"][0]["required"] is True
        assert required["auth_requirements"][0]["config_keys"] == ["api_key"]
        login = descriptor["login_demo"]
        assert login["auth_kind"] == "account_login" and login["connect"] is True
        assert login["auth_requirements"][0]["action"] == "connect_account"
        assert login["auth_requirements"][0]["provider"] == "spotify"
        found = await client.post(
            "/v1/sources/preview", json={"plugin_id": "search_demo", "input": "alpha"}
        )
        assert found.status_code == 200, found.text
        data = found.json()
        assert data["state"] == "ok" and data["plugin_id"] == "search_demo"
        assert data["matches"][0]["config"] == {"slug": "alpha"}
        assert data["items"][0]["title"] == "Hello Story"
        url_match = await client.post(
            "/v1/sources/preview", json={"plugin_id": "search_demo", "input": "demo:beta"}
        )
        assert url_match.status_code == 200, url_match.text
        assert url_match.json()["state"] == "ok"
        absent = await client.post(
            "/v1/sources/preview", json={"plugin_id": "board_demo", "input": "alpha"}
        )
        assert absent.status_code == 200
        assert absent.json()["state"] == "unsupported"
        missing_key = await client.post(
            "/v1/sources/preview", json={"plugin_id": "required_key_demo", "input": "alpha"}
        )
        assert missing_key.status_code == 200
        assert missing_key.json()["state"] == "unsupported"
        assert missing_key.json()["reason"]["code"] == "requires_api_key"
        login_preview = await client.post(
            "/v1/sources/preview", json={"plugin_id": "login_demo", "input": "account"}
        )
        assert login_preview.status_code == 200
        assert login_preview.json()["state"] == "unsupported"
        assert login_preview.json()["reason"]["code"] == "requires_account"
        assert login_preview.json()["reason"]["params"]["setup_input"] == "connect"
        keyed = await client.post(
            "/v1/sources/preview", json={"plugin_id": "keyed_demo", "input": "alpha"}
        )
        assert keyed.status_code == 200, keyed.text
        keyed_data = keyed.json()
        assert keyed_data["state"] == "ok" and keyed_data["available"] is True
        assert seen_headers == ["top-secret-key-123"]
        assert "top-secret-key-123" not in keyed.text
        await _auth(client, session, user_two)
        other = await client.post(
            "/v1/sources/preview", json={"plugin_id": "keyed_demo", "input": "alpha"}
        )
        assert other.status_code == 200
        assert other.json()["state"] == "unsupported"
        assert other.json()["reason"]["code"] == "requires_api_key"
        assert seen_headers == ["top-secret-key-123"]
        await session.execute(text("DELETE FROM plugins WHERE id = 'search_demo'"))
        await session.commit()
        listed = await client.get("/v1/plugins")
        assert "search_demo" not in {row["id"] for row in listed.json()}
        removed = await client.post(
            "/v1/sources/preview", json={"plugin_id": "search_demo", "input": "alpha"}
        )
        assert removed.status_code == 404
        assert removed.json()["code"] == "plugin_unknown"
    await sweep_users(session, [user_one, user_two])


async def test_no_plugin_id_detection_uses_provider_ownership_and_generic_fallback(
    database: Database, session: AsyncSession, clean_plugins: None
) -> None:
    await _seed(session)
    user_id = await make_user(session)
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        host, path = request.url.host, request.url.path
        if host == "example.com" and path == "/feed.xml":
            return httpx.Response(
                200, content=FEED_BYTES, headers={"content-type": "application/rss+xml"}
            )
        if host == "example.com" and path in ("/", "/p/post"):
            return httpx.Response(
                200,
                text="<html><head><title>Plain Page</title></head><body>hi</body></html>",
                headers={"content-type": "text/html"},
            )
        if host == "platformer.substack.com" and path == "/feed":
            return httpx.Response(
                200, content=FEED_BYTES, headers={"content-type": "application/rss+xml"}
            )
        if host == "www.youtube.com":
            return httpx.Response(500)
        return httpx.Response(500)

    async with _client(database, handler=handler) as (_app, client, router):
        await _auth(client, session, user_id)
        scheme_less = (
            await client.post(
                "/v1/sources/preview", json={"input": "example.com/feed.xml", "limit": 1}
            )
        ).json()
        assert scheme_less["state"] == "ok", scheme_less
        assert scheme_less["plugin_id"] == "rss"
        assert scheme_less["detected_provider"] == "rss"
        assert scheme_less["config"] == {"url": "https://example.com/feed.xml"}
        assert scheme_less["available"] is True
        bare = (await client.post("/v1/sources/preview", json={"input": "example.com"})).json()
        assert bare["plugin_id"] == "rss" and bare["detected_provider"] == "rss"
        assert bare["state"] == "no_feed" and bare["available"] is False
        misleading = (
            await client.post("/v1/sources/preview", json={"input": "https://example.com/p/post"})
        ).json()
        assert misleading["plugin_id"] == "rss" and misleading["detected_provider"] == "rss"
        assert misleading["state"] == "no_feed" and misleading["available"] is False
        assert "https://example.com/p/post" in seen
        assert "https://example.com/feed" not in seen
        before = len(router.requests)
        handle = (await client.post("/v1/sources/preview", json={"input": "@Platformer"})).json()
        assert handle["state"] == "ambiguous" and handle["available"] is False
        assert handle["plugin_id"] is None and handle["detected_provider"] is None
        assert handle["reason"]["code"] == "ambiguous"
        assert handle["reason"]["params"]["providers"] == ["substack", "youtube"]
        assert len(router.requests) == before
        substack_choice = (
            await client.post(
                "/v1/sources/preview",
                json={"plugin_id": "substack", "input": "@Platformer", "limit": 1},
            )
        ).json()
        assert substack_choice["state"] == "ok", substack_choice
        assert substack_choice["plugin_id"] == "substack"
        assert substack_choice["detected_provider"] == "substack"
        assert substack_choice["config"] == {"url": "https://platformer.substack.com/feed"}
        youtube_choice = (
            await client.post(
                "/v1/sources/preview", json={"plugin_id": "youtube", "input": "@Platformer"}
            )
        ).json()
        assert youtube_choice["plugin_id"] == "youtube"
        assert youtube_choice["detected_provider"] == "youtube"
        assert youtube_choice["state"] != "ambiguous"
        assert any("youtube.com" in url for url in seen)
        city = (
            await client.post("/v1/sources/preview", json={"input": "Blacksburg, Virginia"})
        ).json()
        assert city["state"] == "unsupported" and city["plugin_id"] == "all_events"
        assert city["detected_provider"] == "all_events" and city["available"] is False
        assert city["reason"]["params"]["setup_input"] == "city"
        paper = (await client.get("/v1/papers/default")).json()
        assert (await client.get(f"/v1/papers/{paper['id']}/sources")).json() == []
    await sweep_users(session, [user_id])


async def test_connected_account_preview_injects_and_refreshes_access_token(
    stack: Stack,
    session: AsyncSession,
    clean_plugins: None,
    users: list[str],
) -> None:
    await _seed(session, {"login_demo"}, fixture_dir=FIXTURE_PLUGINS)
    stack.app.state.settings = stack.app.state.settings.model_copy(
        update={"plugins_dir": FIXTURE_PLUGINS}
    )
    client, _ = await signed_in(stack, users)
    connected = await connect(stack, client)
    assert connected.status_code == 200, connected.text
    connection_id = connected.json()["connection"]["id"]
    first = await client.post(
        "/v1/sources/preview", json={"plugin_id": "login_demo", "input": "account"}
    )
    assert first.status_code == 200, first.text
    data = first.json()
    assert data["state"] == "empty" and data["available"] is True
    assert data["plugin_id"] == "login_demo"
    assert data["matches"][0]["config"] == {"connection_id": "00000000-0000-0000-0000-000000000001"}
    _refresh, access = stack.fake.tokens_of("spotify_ada")
    assert access and access[-1] not in first.text
    assert stack.fake.refresh_calls == 0
    await expire_access_token(session, connection_id)
    second = await client.post(
        "/v1/sources/preview", json={"plugin_id": "login_demo", "input": "account"}
    )
    assert second.status_code == 200, second.text
    assert second.json()["state"] == "empty" and second.json()["available"] is True
    assert stack.fake.refresh_calls == 1
    _refresh2, access2 = stack.fake.tokens_of("spotify_ada")
    assert len(access2) > len(access)
    assert access2[-1] not in second.text
    assert access[-1] not in second.text


async def test_preview_rate_limit_is_typed(
    database: Database, session: AsyncSession, clean_plugins: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import source_preview_plugin

    await _seed(session)
    user_id = await make_user(session)
    monkeypatch.setattr(source_preview_plugin, "PREVIEW_PER_HOUR", 1)
    async with _client(database, handler=_anilist) as (_app, client, _router):
        await _auth(client, session, user_id)
        first = await client.post(
            "/v1/sources/preview", json={"plugin_id": "anilist", "input": "josh"}
        )
        assert first.status_code == 200
        second = await client.post(
            "/v1/sources/preview", json={"plugin_id": "anilist", "input": "josh two"}
        )
        assert second.status_code == 429
        assert second.json()["code"] == "rate_limited"
        assert second.headers.get("retry-after")
    await sweep_users(session, [user_id])


async def test_search_with_no_matches_is_typed_no_results(
    database: Database, session: AsyncSession, clean_plugins: None
) -> None:
    await _seed(session, {"search_demo"}, fixture_dir=FIXTURE_PLUGINS)
    user_id = await make_user(session)
    async with _client(database, plugins_dir=FIXTURE_PLUGINS) as (_app, client, _router):
        await _auth(client, session, user_id)
        response = await client.post(
            "/v1/sources/preview", json={"plugin_id": "search_demo", "input": "!!!"}
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["state"] == "no_results"
        assert data["available"] is False
        assert data["reason"]["kind"] == "source_preview"
        assert data["reason"]["code"] == "no_results"
        assert data["reason"]["params"]["plugin_id"] == "search_demo"
        assert data["reason"]["params"]["setup_input"] == "name"
    await sweep_users(session, [user_id])
