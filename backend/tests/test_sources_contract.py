"""Clean-v1 sources contract: one discriminated POST /v1/sources, no old add paths."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

OLD_ADD_PATHS = (
    "/v1/sources/feed",
    "/v1/sources/substack",
    "/v1/sources/plugin",
    "/v1/sources/recipe",
)


def _api() -> dict[str, Any]:
    from app.export_openapi import DEAD_URL
    from app.config import Settings
    from app.main import create_app

    return create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32)).openapi()


def _body_schemas(spec: dict[str, Any]) -> dict[str, Any]:
    post = spec["paths"]["/v1/sources"]["post"]
    schema = post["requestBody"]["content"]["application/json"]["schema"]
    found: dict[str, Any] = {}
    for option in schema.get("oneOf", schema.get("anyOf", [schema])):
        if "$ref" in option:
            name = option["$ref"].rsplit("/", 1)[-1]
            found[name] = spec["components"]["schemas"][name]
        else:
            found[str(option.get("title", "inline"))] = option
    return found


def test_one_post_sources_replaces_the_four_old_add_paths() -> None:
    spec = _api()
    paths = spec["paths"]
    assert "post" in paths["/v1/sources"], "the canonical add route must exist"
    for old in OLD_ADD_PATHS:
        assert old not in paths, f"{old} must be deleted, not aliased"
    assert "/v1/sources/tags" not in paths, "the unused bulk tag route must be deleted"
    assert "put" in paths["/v1/sources/{source_id}/tags"], "single-source tags stay"
    schemas = spec["components"]["schemas"]
    assert "AssignTagsRequest" not in schemas
    assert "AssignTagsResponse" not in schemas


def test_add_source_body_is_a_typed_discriminated_union() -> None:
    spec = _api()
    post = spec["paths"]["/v1/sources"]["post"]
    schema = post["requestBody"]["content"]["application/json"]["schema"]
    join = schema.get("oneOf", schema.get("anyOf"))
    assert join and len(join) == 4, f"expected four typed variants, got {schema}"
    discriminator = schema.get("discriminator")
    assert discriminator and discriminator["propertyName"] == "type"
    assert set(discriminator["mapping"]) == {"feed", "substack", "plugin", "recipe"}
    bodies = _body_schemas(spec)
    assert len(bodies) == 4
    for variant in ("feed", "substack", "plugin", "recipe"):
        schema_name = discriminator["mapping"][variant].rsplit("/", 1)[-1]
        body = bodies[schema_name]
        assert body["properties"]["type"]["const"] == variant
        assert "type" in body["required"]
        assert body.get("additionalProperties") is False
        assert {"profile_id", "verify", "tags"} <= set(body["properties"])
        assert body["properties"]["verify"]["default"] is True
    required = {
        "feed": {"url"},
        "substack": {"handle_or_url"},
        "plugin": {"plugin_id", "config", "name"},
        "recipe": {"recipe_id"},
    }
    mapping = discriminator["mapping"]
    for variant, names in required.items():
        body = bodies[mapping[variant].rsplit("/", 1)[-1]]
        assert names <= set(body["required"]), (variant, body["required"])


def _adapter() -> TypeAdapter[Any]:
    from app.api.v1.source_shapes import AddSourceRequest

    return TypeAdapter(AddSourceRequest)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"type": "podcast", "url": "https://example.com/feed"},
        {"type": "feed", "handle_or_url": "demo"},
        {"type": "substack", "url": "https://example.com/feed"},
        {"type": "plugin", "plugin_id": "all_events", "config": {}},
        {"type": "recipe"},
        {"type": "feed", "url": "https://example.com/feed", "extra": "nope"},
        {"type": "plugin", "plugin_id": "all_events", "config": {}, "name": "City", "alias": 7},
    ],
)
def test_bad_add_source_bodies_are_rejected(body: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        _adapter().validate_python(body)


@pytest.mark.parametrize(
    "body",
    [
        {"type": "feed", "url": "https://example.com/feed"},
        {"type": "substack", "handle_or_url": "demo"},
        {
            "type": "plugin",
            "plugin_id": "all_events",
            "config": {"city": "blacksburg"},
            "name": "Blacksburg",
        },
        {"type": "recipe", "recipe_id": "00000000-0000-4000-8000-000000000001"},
    ],
)
def test_good_add_source_bodies_parse_by_type(body: dict[str, Any]) -> None:
    parsed = _adapter().validate_python(body)
    assert parsed.type == body["type"]
