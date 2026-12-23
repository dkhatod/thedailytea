"""Source identity rules: readOnly schema fields decide which follows are one source."""

from __future__ import annotations

from typing import Any

import pytest

from app.core.sources import config_hash, identity_config
from app.core.sources.identity import IdentityNotDeclaredError
from app.core.sources.settings import InvalidConfigError

SIMPLE: dict[str, Any] = {
    "type": "object",
    "required": ["url"],
    "properties": {
        "url": {"type": "string", "readOnly": True},
        "full_text": {"type": "boolean", "default": True},
    },
}
CITY: dict[str, Any] = {
    "type": "object",
    "required": ["city"],
    "properties": {
        "city": {"type": "string", "readOnly": True},
        "window": {"type": "string", "default": "all"},
        "limit": {"type": "integer", "default": 50},
    },
}
USER: dict[str, Any] = {
    "type": "object",
    "required": ["username"],
    "properties": {
        "username": {"type": "string", "readOnly": True},
        "upcoming_days": {"type": "integer", "default": 7},
    },
}


def test_config_hash_ignores_key_order() -> None:
    assert config_hash({"a": 1, "url": "x"}) == config_hash({"url": "x", "a": 1})
    assert config_hash({"url": "x"}) != config_hash({"url": "y"})


def test_identity_config_keeps_only_the_declared_read_only_fields() -> None:
    assert identity_config(
        "rss", SIMPLE, {"url": "https://a.example/feed", "full_text": False}
    ) == {"url": "https://a.example/feed"}
    config = {"city": "blacksburg", "window": "today", "limit": 10}
    assert identity_config("all_events", CITY, config) == {"city": "blacksburg"}
    assert identity_config("anilist", USER, {"username": "reader", "upcoming_days": 3}) == {
        "username": "reader"
    }


def test_a_schema_without_a_read_only_field_is_a_typed_422_not_a_value_error() -> None:
    schema = {"type": "object", "properties": {"handle": {"type": "string"}}}
    for bad in (schema, None):
        with pytest.raises(IdentityNotDeclaredError) as e:
            identity_config("some_plugin", bad, {"handle": "@someone"})
        assert e.value.code == "plugin_identity_missing"
        assert e.value.http_status == 422
        assert e.value.errors == [{"field": "some_plugin", "code": "identity_missing"}]


def test_a_config_missing_its_identity_key_is_invalid_config() -> None:
    with pytest.raises(InvalidConfigError) as e:
        identity_config("all_events", CITY, {"window": "all"})
    assert e.value.code == "invalid_config"
    assert e.value.http_status == 422
    assert e.value.errors == [{"field": "city", "code": "required"}]


def test_differing_settings_do_not_change_identity() -> None:
    base = {"url": "https://a.example/feed"}
    full = {**base, "full_text": True}
    summary = {**base, "full_text": False}
    assert config_hash(identity_config("rss", SIMPLE, full)) == config_hash(
        identity_config("rss", SIMPLE, summary)
    )
    assert config_hash(identity_config("rss", SIMPLE, full)) == config_hash(
        identity_config("rss", SIMPLE, base)
    )
