"""Saved recipes and their install path, against a real Postgres (ADR-0069)."""

from __future__ import annotations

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
    assert [(row["id"], row["name"]) for row in listed.json()] == [
        (created["id"], "Example")
    ]
    assert (await api.delete(f"/v1/recipes/{created['id']}")).status_code == 204
    assert (await api.get("/v1/recipes")).json() == []


async def test_a_duplicate_name_is_refused(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    await _create(api)
    r = await api.post("/v1/recipes", json={"name": "Example", "recipe": RECIPE})
    assert r.status_code == 409
    assert r.json()["code"] == "recipe_name_taken"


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
