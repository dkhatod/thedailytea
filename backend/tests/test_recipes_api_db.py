"""Saved recipes and their install path, against a real Postgres (ADR-0069)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import PluginHost
from app.services.plugin_quality import record_loaded_plugins
from tests.feeds import REPO_ROOT, sign_up

pytestmark = pytest.mark.slow

RECIPE = {
    "url": "https://example.com/list",
    "items": "article",
    "fields": {
        "title": {"selector": "h2"},
        "url": {"selector": "a", "attr": "href"},
    },
}


@pytest.fixture()
async def catalog(session: AsyncSession) -> AsyncIterator[None]:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    await record_loaded_plugins(session, (p.manifest for p in loaded))
    await session.commit()
    yield


async def _create(api: httpx.AsyncClient, name: str = "Example") -> dict:
    r = await api.post("/v1/recipes", json={"name": name, "recipe": RECIPE})
    assert r.status_code == 201, r.text
    return r.json()


async def test_a_recipe_is_saved_listed_and_deleted(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    created = await _create(api)
    assert created["recipe"] == RECIPE
    listed = await api.get("/v1/recipes")
    assert listed.status_code == 200
    assert [(row["id"], row["name"]) for row in listed.json()] == [(created["id"], "Example")]
    assert (await api.delete(f"/v1/recipes/{created['id']}")).status_code == 204
    assert (await api.get("/v1/recipes")).json() == []


async def test_a_recipe_can_be_renamed_and_rewritten(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    created = await _create(api)
    changed = {
        **RECIPE,
        "items": "main article",
        "fields": {
            "title": {"selector": "h3"},
            "url": {"selector": "a", "attr": "href"},
            "body": {"selector": ".story", "html": True},
        },
    }
    r = await api.patch(
        f"/v1/recipes/{created['id']}",
        json={"name": "Example, revised", "recipe": changed},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["id"] == created["id"]
    assert body["name"] == "Example, revised"
    assert body["recipe"] == changed
    assert body["updated_at"] >= created["updated_at"]
    listed = await api.get("/v1/recipes")
    assert [(row["id"], row["name"]) for row in listed.json()] == [
        (created["id"], "Example, revised")
    ]


async def test_an_edit_keeps_the_parts_it_did_not_send(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    created = await _create(api)
    r = await api.patch(f"/v1/recipes/{created['id']}", json={"name": "Renamed"})
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Renamed"
    assert r.json()["recipe"] == RECIPE


async def test_an_edit_cannot_take_another_recipe_name(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    first = await _create(api)
    await _create(api, "Other")
    r = await api.patch(f"/v1/recipes/{first['id']}", json={"name": "Other"})
    assert r.status_code == 409
    assert r.json()["code"] == "recipe_name_taken"


async def test_a_second_user_cannot_edit_the_recipe(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    created = await _create(api)
    await sign_up(api, users)
    r = await api.patch(f"/v1/recipes/{created['id']}", json={"name": "Mine now"})
    assert r.status_code == 404


async def test_a_duplicate_name_is_refused(api: httpx.AsyncClient, users: list[str]) -> None:
    await sign_up(api, users)
    await _create(api)
    r = await api.post("/v1/recipes", json={"name": "Example", "recipe": RECIPE})
    assert r.status_code == 409
    assert r.json()["code"] == "recipe_name_taken"


async def test_a_recipe_can_be_previewed_without_storing_it(
    api: httpx.AsyncClient, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_up(api, users)

    async def fake_preview(recipe: dict, *, allow_stealth_render: bool = False) -> dict:
        assert recipe == RECIPE
        return {
            "page_url": "https://example.com/list",
            "status": 200,
            "mode": "http",
            "fetched_at": "2026-11-09T20:00:00+00:00",
            "elapsed_ms": 12,
            "item_count": 1,
            "items": [
                {
                    "title": "A story",
                    "url": "https://example.com/a",
                    "body_text": "The body.",
                    "summary": "",
                    "author": "Ada",
                    "published_at": "",
                    "image": "",
                    "found": {"title": True, "url": True, "body": True},
                }
            ],
            "fields": ["title", "url", "body"],
        }

    monkeypatch.setattr("app.api.v1.recipes.preview_recipe", fake_preview)
    r = await api.post("/v1/recipes/preview", json={"recipe": RECIPE})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["items"][0]["title"] == "A story"
    assert body["item_count"] == 1
    assert (await api.get("/v1/recipes")).json() == []


async def test_an_invalid_recipe_is_refused_before_storage(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    bad = {**RECIPE, "fields": {"title": {"selector": "h2"}}}
    r = await api.post("/v1/recipes", json={"name": "Bad", "recipe": bad})
    assert r.status_code == 422
    assert r.json()["code"] == "invalid_recipe"
    assert (await api.get("/v1/recipes")).json() == []


async def test_a_second_user_cannot_see_or_delete_the_recipe(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    created = await _create(api)
    await sign_up(api, users)
    assert (await api.get("/v1/recipes")).json() == []
    assert (await api.delete(f"/v1/recipes/{created['id']}")).status_code == 404


async def test_a_recipe_installs_as_a_web_source(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    await sign_up(api, users)
    created = await _create(api)
    r = await api.post(
        "/v1/sources/recipe",
        json={"recipe_id": created["id"], "name": "Example list", "verify": False},
    )
    assert r.status_code == 201, r.text
    source_id = r.json()["source_id"]
    settings = await api.get(f"/v1/sources/{source_id}/settings")
    assert settings.status_code == 200
    body = settings.json()
    assert body["plugin_id"] == "web_recipe"
    assert {key: body["config"][key] for key in RECIPE} == RECIPE
    assert body["config"]["mode"] == "http"
    assert body["config"]["limit"] == 50
