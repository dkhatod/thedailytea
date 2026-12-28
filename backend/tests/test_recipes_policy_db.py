"""Recipe preview and inspect routes follow the caller's account fetch policy."""

from __future__ import annotations

import httpx
import pytest

from tests.feeds import sign_up

pytestmark = pytest.mark.slow

RECIPE = {
    "url": "https://example.com/list",
    "items": "article",
    "fields": {
        "title": {"selector": "h2"},
        "url": {"selector": "a", "attr": "href"},
    },
}

PREVIEW = {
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


async def _set_policy(api: httpx.AsyncClient, mode: str) -> None:
    updated = await api.put("/v1/me/fetch-policy", json={"mode": mode})
    assert updated.status_code == 200, updated.text


async def test_recipe_preview_follows_the_account_fetch_policy(
    api: httpx.AsyncClient, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_up(api, users)
    seen: list[bool] = []

    async def fake_preview(recipe: dict, *, allow_stealth_render: bool = False) -> dict:
        assert recipe == RECIPE
        seen.append(allow_stealth_render)
        return PREVIEW

    monkeypatch.setattr("app.api.v1.recipes.preview_recipe", fake_preview)
    default = await api.post("/v1/recipes/preview", json={"recipe": RECIPE})
    assert default.status_code == 200, default.text
    await _set_policy(api, "safe")
    safe = await api.post("/v1/recipes/preview", json={"recipe": RECIPE})
    assert safe.status_code == 200, safe.text
    await _set_policy(api, "stealth")
    stealth = await api.post("/v1/recipes/preview", json={"recipe": RECIPE})
    assert stealth.status_code == 200, stealth.text
    assert seen == [True, False, True]


async def test_recipe_inspect_follows_the_account_fetch_policy(
    api: httpx.AsyncClient, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_up(api, users)
    seen: list[bool] = []

    async def fake_inspect(
        *, url: object, mode: object, user_id: object, allow_stealth_render: bool = False
    ) -> dict:
        seen.append(allow_stealth_render)
        return {
            "token": None,
            "live": False,
            "page_url": str(url),
            "status": 200,
            "mode": str(mode),
            "fetched_at": "2026-11-09T20:00:00+00:00",
            "elapsed_ms": 5,
            "bytes": 10,
            "items": [],
        }

    monkeypatch.setattr("app.api.v1.recipes.inspect_page", fake_inspect)
    default = await api.post(
        "/v1/recipes/inspect", json={"url": "https://example.com/list", "mode": "render"}
    )
    assert default.status_code == 200, default.text
    await _set_policy(api, "safe")
    safe = await api.post(
        "/v1/recipes/inspect", json={"url": "https://example.com/list", "mode": "render"}
    )
    assert safe.status_code == 200, safe.text
    await _set_policy(api, "stealth")
    stealth = await api.post(
        "/v1/recipes/inspect", json={"url": "https://example.com/list", "mode": "render"}
    )
    assert stealth.status_code == 200, stealth.text
    assert seen == [True, False, True]
