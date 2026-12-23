"""The clean-v1 discriminated POST /v1/sources, against a real Postgres."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import PluginHost
from app.services.plugins import record_loaded_plugins
from tests.feeds import REPO_ROOT, sign_up

pytestmark = pytest.mark.slow

RECIPE = {
    "url": "https://example.com/list",
    "items": "article",
    "fields": {"title": {"selector": "h2"}, "url": {"selector": "a", "attr": "href"}},
}


@pytest.fixture()
async def catalog(session: AsyncSession) -> AsyncIterator[None]:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    await record_loaded_plugins(session, (p.manifest for p in loaded))
    await session.commit()
    yield


def assert_problem(response: httpx.Response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    body = response.json()
    assert body["status"] == status
    assert body["code"] == code
    assert body["category"]
    assert body["request_id"]
    return body


async def _sources(api: httpx.AsyncClient) -> list[dict]:
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    return (await api.get(f"/v1/profiles/{paper}/sources")).json()


async def test_feed_and_substack_add_through_the_one_route(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    feed_response = await api.post(
        "/v1/sources",
        json={"type": "feed", "url": "https://example.com/feed.xml", "verify": False},
    )
    assert feed_response.status_code == 201, feed_response.text
    feed_body = feed_response.json()
    assert feed_body["feed_url"] == "https://example.com/feed.xml"
    assert feed_body["created"] is True
    assert feed_body["already_following"] is False

    again = await api.post(
        "/v1/sources",
        json={"type": "feed", "url": "https://example.com/feed.xml", "verify": False},
    )
    assert again.status_code == 201, again.text
    assert again.json()["source_id"] == feed_body["source_id"]
    assert again.json()["created"] is False
    assert again.json()["already_following"] is True

    substack = await api.post(
        "/v1/sources", json={"type": "substack", "handle_or_url": "demo", "verify": False}
    )
    assert substack.status_code == 201, substack.text
    assert substack.json()["feed_url"] == "https://demo.substack.com/feed"
    listed = await _sources(api)
    assert sorted(row["plugin_id"] for row in listed) == ["rss", "substack"]


async def test_plugin_and_recipe_add_through_the_one_route(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str], catalog: None
) -> None:
    await sign_up(api, users)
    plugin = await api.post(
        "/v1/sources",
        json={
            "type": "plugin",
            "plugin_id": "all_events",
            "config": {"city": "blacksburg"},
            "name": "Blacksburg",
            "verify": False,
        },
    )
    assert plugin.status_code == 201, plugin.text
    plugin_body = plugin.json()
    assert plugin_body["feed_url"] is None
    assert plugin_body["name"] == "Blacksburg"
    settings = (await api.get(f"/v1/sources/{plugin_body['source_id']}/settings")).json()
    assert settings["plugin_id"] == "all_events"
    assert settings["config"]["city"] == "blacksburg"

    created = await api.post("/v1/recipes", json={"name": "Example", "recipe": RECIPE})
    assert created.status_code == 201, created.text
    recipe = await api.post(
        "/v1/sources",
        json={
            "type": "recipe",
            "recipe_id": created.json()["id"],
            "name": "Example list",
            "verify": False,
        },
    )
    assert recipe.status_code == 201, recipe.text
    recipe_settings = (await api.get(f"/v1/sources/{recipe.json()['source_id']}/settings")).json()
    assert recipe_settings["plugin_id"] == "web_recipe"
    assert recipe_settings["config"]["url"] == RECIPE["url"]


async def test_cross_user_profile_and_recipe_are_404(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    await sign_up(api, users)
    paper = (await api.get("/v1/profiles/default")).json()
    created = await api.post("/v1/recipes", json={"name": "Mine", "recipe": RECIPE})
    assert created.status_code == 201, created.text
    foreign_recipe = created.json()["id"]
    api.cookies.clear()
    await sign_up(api, users)
    foreign_profile = await api.get(f"/v1/profiles/{paper['id']}")
    assert foreign_profile.status_code == 404

    other = await api.post(
        "/v1/sources",
        json={"type": "recipe", "recipe_id": foreign_recipe, "verify": False},
    )
    assert_problem(other, 404, "not_found")

    missing_profile = await api.post(
        "/v1/sources",
        json={
            "type": "feed",
            "url": "https://example.com/feed.xml",
            "profile_id": str(uuid.uuid4()),
            "verify": False,
        },
    )
    assert_problem(missing_profile, 404, "not_found")
    assert await _sources(api) == []


async def test_unknown_plugin_is_404_and_invalid_config_is_422(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    await sign_up(api, users)
    unknown = await api.post(
        "/v1/sources",
        json={
            "type": "plugin",
            "plugin_id": "not_a_plugin",
            "config": {},
            "name": "Nope",
            "verify": False,
        },
    )
    assert_problem(unknown, 404, "plugin_unknown")

    invalid = await api.post(
        "/v1/sources",
        json={
            "type": "plugin",
            "plugin_id": "all_events",
            "config": {"city": "NOT A CITY"},
            "name": "Nope",
            "verify": False,
        },
    )
    body = assert_problem(invalid, 422, "invalid_config")
    assert body["errors"]
    assert await _sources(api) == []


async def test_typed_form_errors_name_the_field_and_never_echo_values(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)

    missing = await api.post("/v1/sources", json={})
    body = assert_problem(missing, 422, "validation_error")
    assert body["errors"] == [{"field": "", "code": "union_tag_not_found", "pointer": ""}]

    unknown = await api.post("/v1/sources", json={"type": "podcast", "url": "https://example.com"})
    body = assert_problem(unknown, 422, "validation_error")
    assert body["errors"] == [{"field": "", "code": "union_tag_invalid", "pointer": ""}]
    assert "podcast" not in unknown.text

    wrong_shape = await api.post("/v1/sources", json={"type": "feed", "handle_or_url": "demo"})
    body = assert_problem(wrong_shape, 422, "validation_error")
    assert {error["pointer"] for error in body["errors"]} == {"/url", "/handle_or_url"}
    assert {error["code"] for error in body["errors"]} == {"missing", "extra_forbidden"}
    assert "demo" not in wrong_shape.text

    extra = await api.post(
        "/v1/sources",
        json={"type": "feed", "url": "https://example.com/f", "secret_marker": "do-not-echo"},
    )
    body = assert_problem(extra, 422, "validation_error")
    assert body["errors"] == [
        {"field": "secret_marker", "code": "extra_forbidden", "pointer": "/secret_marker"}
    ]
    assert "do-not-echo" not in extra.text

    many = await api.post(
        "/v1/sources",
        json={
            "type": "plugin",
            "plugin_id": "all_events",
            "config": {},
            "name": "City",
            **{f"extra_{i}": f"value-{i}" for i in range(60)},
        },
    )
    body = assert_problem(many, 422, "validation_error")
    assert body["errors_truncated"] is True
    assert len(body["errors"]) == 50
    assert "value-0" not in many.text


async def test_the_add_route_needs_a_session_and_same_origin(
    api: httpx.AsyncClient,
) -> None:
    anonymous = await api.post(
        "/v1/sources", json={"type": "feed", "url": "https://example.com/feed.xml"}
    )
    assert anonymous.status_code == 401, anonymous.text
    body = anonymous.json()
    assert body["category"] == "auth"
    assert body["request_id"]


async def test_old_add_routes_and_bulk_tags_are_gone(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    await sign_up(api, users)
    created = await api.post(
        "/v1/sources", json={"type": "substack", "handle_or_url": "demo", "verify": False}
    )
    assert created.status_code == 201, created.text
    source_id = created.json()["source_id"]

    old = [
        ("/v1/sources/feed", {"url": "https://example.com/feed.xml", "verify": False}),
        ("/v1/sources/substack", {"handle_or_url": "other", "verify": False}),
        (
            "/v1/sources/plugin",
            {
                "plugin_id": "all_events",
                "config": {"city": "blacksburg"},
                "name": "Blacksburg",
                "verify": False,
            },
        ),
        ("/v1/sources/recipe", {"recipe_id": str(uuid.uuid4()), "verify": False}),
    ]
    for path, payload in old:
        response = await api.post(path, json=payload)
        assert response.status_code in (404, 405), (path, response.text)
        assert response.json()["code"] in {"not_found", "method_not_allowed"}

    bulk = await api.put("/v1/sources/tags", json={"source_ids": [source_id], "add": ["Tech"]})
    assert bulk.status_code in (404, 405), bulk.text
    assert bulk.json()["code"] in {"not_found", "method_not_allowed"}

    listed = await _sources(api)
    assert len(listed) == 1
    assert listed[0]["id"] == source_id
    assert listed[0]["channels"] == ["article"]


async def test_bad_origin_is_refused_on_add(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    response = await api.post(
        "/v1/sources",
        json={"type": "feed", "url": "https://example.com/feed.xml", "verify": False},
        headers={"origin": "https://evil.invalid"},
    )
    assert_problem(response, 403, "origin_mismatch")
