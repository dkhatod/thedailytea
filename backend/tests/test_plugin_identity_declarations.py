"""First-party and fixture plugins keep their identity from their schemas alone."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.core.sources import config_hash, identity_config
from app.core.sources.identity import identity_keys
from thedailytea_sdk.manifest import load_manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_PLUGINS = Path(__file__).parent / "fixtures" / "plugins"

BUILTIN_IDENTITY: dict[str, tuple[str, ...]] = {
    "all_events": ("city",),
    "anilist": ("username",),
    "google_news": ("feed",),
    "rss": ("url",),
    "spotify": ("connection_id",),
    "substack": ("url",),
    "web_recipe": ("items", "url"),
    "youtube": ("url",),
}

BUILTIN_IDENTITY_CONFIGS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "all_events": (
        {"city": "blacksburg", "window": "today", "limit": 10, "timezone": "America/New_York"},
        {"city": "blacksburg"},
    ),
    "anilist": (
        {"username": "reader", "upcoming_days": 3, "trending_manga": True},
        {"username": "reader"},
    ),
    "google_news": (
        {"feed": "search:climate change", "edition": "GB:en", "limit": 40},
        {"feed": "search:climate change"},
    ),
    "rss": (
        {"url": "https://a.example/feed", "full_text": False},
        {"url": "https://a.example/feed"},
    ),
    "spotify": (
        {"connection_id": "00000000-0000-0000-0000-000000000001", "new_releases": True},
        {"connection_id": "00000000-0000-0000-0000-000000000001"},
    ),
    "substack": (
        {"url": "https://a.substack.com/feed", "include_paid": True},
        {"url": "https://a.substack.com/feed"},
    ),
    "web_recipe": (
        {
            "url": "https://a.example/list",
            "items": "article",
            "mode": "http",
            "fields": {"title": {"selector": "h2"}},
        },
        {"items": "article", "url": "https://a.example/list"},
    ),
    "youtube": (
        {"url": "https://www.youtube.com/@mkbhd", "limit": 50},
        {"url": "https://www.youtube.com/@mkbhd"},
    ),
}


def test_every_first_party_plugin_declares_the_same_identity_keys_as_before() -> None:
    for plugin_id, expected in BUILTIN_IDENTITY.items():
        manifest = load_manifest(REPO_ROOT / "plugins" / plugin_id / "plugin.toml")
        assert manifest.config_schema is not None
        assert identity_keys(manifest.config_schema) == expected


def test_every_first_party_plugin_projects_the_same_identity_from_its_schema() -> None:
    for plugin_id, (config, expected) in BUILTIN_IDENTITY_CONFIGS.items():
        manifest = load_manifest(REPO_ROOT / "plugins" / plugin_id / "plugin.toml")
        assert identity_config(plugin_id, manifest.config_schema, config) == expected


def test_the_rss_hash_is_the_same_golden_value_as_before_schema_identity() -> None:
    expected = hashlib.sha256(
        json.dumps(
            {"url": "https://a.example/feed"}, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
    manifest = load_manifest(REPO_ROOT / "plugins" / "rss" / "plugin.toml")
    assert (
        config_hash(
            identity_config("rss", manifest.config_schema, {"url": "https://a.example/feed"})
        )
        == expected
    )


BOARD: dict[str, Any] = {
    "type": "object",
    "required": ["tenant", "board"],
    "properties": {
        "tenant": {"type": "string", "readOnly": True},
        "board": {"type": "string", "readOnly": True},
        "limit": {"type": "integer", "default": 10},
    },
}


def test_a_new_plugin_declares_multiple_identity_keys_in_its_schema_alone() -> None:
    config = {"tenant": "acme", "board": "reading", "limit": 25}
    assert identity_keys(BOARD) == ("board", "tenant")
    assert identity_config("board_demo", BOARD, config) == {"board": "reading", "tenant": "acme"}
    assert config_hash(identity_config("board_demo", BOARD, config)) == config_hash(
        identity_config("board_demo", BOARD, {"tenant": "acme", "board": "reading"})
    )
    assert config_hash(identity_config("board_demo", BOARD, config)) != config_hash(
        identity_config("board_demo", BOARD, {"tenant": "acme", "board": "watchlist"})
    )


def test_the_operator_fixture_plugin_loads_with_its_two_identity_keys() -> None:
    manifest = load_manifest(FIXTURE_PLUGINS / "board_demo" / "plugin.toml")
    assert manifest.config_schema is not None
    assert identity_keys(manifest.config_schema) == ("board", "tenant")
