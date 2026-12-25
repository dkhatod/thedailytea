"""Provider capability descriptors and plugin search/match implementations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest

from app.plugins.host import PluginHost
from app.plugins.manifest import ManifestError, load_manifest
from app.plugins.sdk import SearchQuery, TypedFailure
from app.services.source_capabilities import capabilities_from_manifest

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "backend" / "tests" / "fixtures"

EXPECTED = {
    "substack": (True, "handle_or_link", None, False, True),
    "youtube": (True, "handle_or_link", ("name", "api_key"), True, True),
    "google_news": (True, "words", ("query", "none"), True, True),
    "anilist": (True, "name", ("name", "none"), True, True),
    "all_events": (True, "city", None, False, False),
    "rss": (True, "url", None, False, True),
    "web_recipe": (False, "url", None, False, True),
    "spotify": (False, "connect", None, False, False),
}


def _host() -> dict[str, Any]:
    loaded, _ = PluginHost(REPO / "plugins").discover()
    return {plugin.manifest.id: plugin for plugin in loaded}


def test_builtin_provider_capability_matrix_is_data_derived() -> None:
    plugins = _host()
    assert set(plugins) == set(EXPECTED)
    for plugin_id, (
        url_extract,
        setup_input,
        search,
        preview_name,
        preview_url,
    ) in EXPECTED.items():
        manifest = plugins[plugin_id].manifest
        row = {
            "config_schema": manifest.config_schema,
            "auth_provider": manifest.auth_provider,
            "capabilities": {
                "url_extract": manifest.capabilities.url_extract,
                "setup_input": manifest.capabilities.setup_input,
                "name_search": (
                    {
                        "mode": manifest.capabilities.name_search.mode,
                        "requires": manifest.capabilities.name_search.requires,
                    }
                    if manifest.capabilities.name_search
                    else None
                ),
                "preview": {
                    "name": manifest.capabilities.preview.name,
                    "url": manifest.capabilities.preview.url,
                },
            },
        }
        cap = capabilities_from_manifest(row)
        assert cap.url_extract is url_extract
        assert cap.setup_input == setup_input
        assert (cap.name_search is not None) is (search is not None)
        if search:
            assert cap.name_search is not None
            assert (cap.name_search.mode, cap.name_search.requires) == search
        assert cap.preview.name is preview_name
        assert cap.preview.url is preview_url
    assert capabilities_from_manifest({"auth_provider": "spotify"}).connect is True


def test_builtin_auth_requirements_are_typed_and_complete() -> None:
    plugins = _host()
    descriptors = {
        plugin_id: capabilities_from_manifest(
            {
                "name": plugin.manifest.name,
                "config_schema": plugin.manifest.config_schema,
                "auth_provider": plugin.manifest.auth_provider,
                "auth_label": plugin.manifest.auth_label,
                "auth_benefit": plugin.manifest.auth_benefit,
                "auth_help": plugin.manifest.auth_help,
                "capabilities": {},
            }
        )
        for plugin_id, plugin in plugins.items()
    }
    substack = descriptors["substack"]
    assert substack.auth_kind == "optional_key"
    assert len(substack.auth_requirements) == 1
    key = substack.auth_requirements[0]
    assert (key.kind, key.config_keys, key.required, key.secret, key.action) == (
        "optional_key",
        ["session_cookie"],
        False,
        True,
        "save_key",
    )
    assert key.label == "Substack login (session cookie)"
    assert "paid posts" in key.benefit and "substack.sid" in key.help
    youtube = descriptors["youtube"]
    assert youtube.auth_kind == "optional_key"
    yt_key = youtube.auth_requirements[0]
    assert (yt_key.kind, yt_key.config_keys, yt_key.required) == (
        "optional_key",
        ["api_key"],
        False,
    )
    assert "search" in yt_key.benefit and "Google Cloud" in yt_key.help
    spotify = descriptors["spotify"]
    assert spotify.auth_kind == "account_login"
    login = spotify.auth_requirements[0]
    assert (login.kind, login.config_keys, login.required, login.secret, login.action) == (
        "account_login",
        [],
        True,
        False,
        "connect_account",
    )
    assert login.provider == "spotify" and login.label == "Spotify account"
    assert "artists" in login.benefit
    for plugin_id in ("anilist", "all_events", "rss", "google_news", "web_recipe"):
        assert descriptors[plugin_id].auth_kind == "none"
        assert descriptors[plugin_id].auth_requirements == []


def test_bad_capability_manifest_is_rejected(tmp_path: Path) -> None:
    base = """id = "demo"
name = "Demo"
version = "1.0.0"
sdk = ">=1.0,<2.0"
produces = ["article@1"]
[capabilities]
"""
    cases = [
        'name_search = "name"\n',
        'name_search = { mode = "other" }\n',
        'name_search = { mode = "name", requires = "magic" }\n',
        'setup_input = "nonsense"\n',
        'preview = { name = "yes" }\n',
        "mystery = true\n",
    ]
    for extra in cases:
        path = tmp_path / "plugin.toml"
        path.write_text(base + extra, encoding="utf-8")
        with pytest.raises(ManifestError) as exc:
            load_manifest(path)
        assert exc.value.kind == "bad_capabilities"


class _Ctx:
    def __init__(self, handler: Any) -> None:
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_anilist_search_maps_public_graphql_users_lowercase() -> None:
    plugins = _host()
    body = (FIXTURES / "provider_search" / "anilist_users_josh.json").read_bytes()
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=body, headers={"content-type": "application/json"})

    ctx = _Ctx(handler)
    found = await plugins["anilist"].module.search(ctx, SearchQuery(text="josh", limit=3))
    assert isinstance(found, list)
    assert [one["config"] for one in found] == [
        {"username": "joshjoshjoshjosh"},
        {"username": "joshjoshjosh"},
        {"username": "joshijosh"},
    ]
    assert found[0]["display_name"] == "joshjoshjoshjosh"
    assert found[0]["avatar_url"].startswith("https://")
    assert str(requests[0].url) == "https://graphql.anilist.co"
    match = plugins["anilist"].module.match_url("https://anilist.co/user/Josh/animelist")
    assert match.config == {"username": "josh"}


@pytest.mark.asyncio
async def test_youtube_search_needs_key_and_maps_documented_channel_shape() -> None:
    plugins = _host()
    module = plugins["youtube"].module
    missing = await module.search(
        _Ctx(lambda request: httpx.Response(500)), SearchQuery(text="MrBeast", limit=3)
    )
    assert isinstance(missing, TypedFailure) and missing.kind == "auth_required"
    payload = {
        "items": [
            {
                "id": {"kind": "youtube#channel", "channelId": "UCX6OQ3DkcsbYNE6H8uQQuVA"},
                "snippet": {
                    "title": "MrBeast",
                    "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/x/hqdefault.jpg"}},
                },
            }
        ]
    }
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=payload)

    found = await module.search(
        _Ctx(handler),
        SearchQuery(text="MrBeast", limit=3, credentials={"api_key": "secret-test-key"}),
    )
    assert isinstance(found, list)
    assert found[0]["config"] == {"url": "https://www.youtube.com/channel/UCX6OQ3DkcsbYNE6H8uQQuVA"}
    assert found[0]["source_name"] == "MrBeast"
    assert requests[0].headers["x-goog-api-key"] == "secret-test-key"
    assert "secret-test-key" not in str(found)
    match = module.match_url("https://youtu.be/dQw4w9WgXcQ?t=3")
    assert match.config == {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}


@pytest.mark.asyncio
async def test_google_news_query_search_and_link_match_need_no_network() -> None:
    plugins = _host()
    module = plugins["google_news"].module
    ctx = _Ctx(lambda request: httpx.Response(500))
    for query, feed in [
        ("Technology", "topic:TECHNOLOGY"),
        ("tech", "topic:TECHNOLOGY"),
        ("climate change", "search:climate change"),
        ("https://news.google.com/rss/search?q=climate+change", "search:climate change"),
    ]:
        found = await module.search(ctx, SearchQuery(text=query, limit=5))
        assert isinstance(found, list)
        assert found[0]["config"] == {"feed": feed}
    match = module.match_url("https://news.google.com/rss/headlines/section/topic/TECHNOLOGY")
    assert match is not None and match.config == {"feed": "topic:TECHNOLOGY"}
    assert module.match_url("https://example.com/search?q=x") is None


def test_substack_and_allevent_url_detection_is_pure() -> None:
    plugins = _host()
    substack = plugins["substack"].module
    assert substack.match_url("@Platformer").config == {
        "url": "https://platformer.substack.com/feed"
    }
    assert substack.match_url("https://substack.com/@writer").config == {
        "url": "https://substack.com/@writer"
    }
    assert substack.match_url("https://open.substack.com/pub/name/p/post").config == {
        "url": "https://name.substack.com/feed"
    }
    events = plugins["all_events"].module
    assert events.match_url("https://allevents.in/blacksburg/all").config == {"city": "blacksburg"}
    assert events.match_url("Blacksburg, Virginia").config == {"city": "blacksburg"}
