"""Live route contract for the recipe desk: inspect reads once, probe redeems."""

from __future__ import annotations

import uuid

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


def assert_problem(response: httpx.Response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    body = response.json()
    assert body["status"] == status
    assert body["code"] == code
    assert body["request_id"]
    return body


async def test_inspect_requires_a_session_origin_and_url(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    anonymous = await api.post("/v1/recipes/inspect", json={"url": "https://example.com/list"})
    assert anonymous.status_code == 401, anonymous.text
    assert anonymous.json()["category"] == "auth"

    await sign_up(api, users)
    origin = await api.post(
        "/v1/recipes/inspect",
        json={"url": "https://example.com/list"},
        headers={"origin": "https://evil.invalid"},
    )
    assert_problem(origin, 403, "origin_mismatch")

    missing = await api.post("/v1/recipes/inspect", json={})
    body = assert_problem(missing, 422, "validation_error")
    assert body["errors"] == [{"field": "url", "code": "missing", "pointer": "/url"}]

    bad_mode = await api.post(
        "/v1/recipes/inspect", json={"url": "https://example.com/list", "mode": "browser"}
    )
    body = assert_problem(bad_mode, 422, "validation_error")
    assert body["errors"][0]["pointer"] == "/mode"


async def test_inspect_returns_the_held_page_and_spends_the_shared_budget(
    api: httpx.AsyncClient, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_up(api, users)
    calls: list[dict] = []

    async def fake_rate(*_args: object, **kwargs: object) -> None:
        calls.append(kwargs)

    async def fake_inspect(*, url: object, mode: object, user_id: uuid.UUID) -> dict:
        assert (url, mode) == ("https://example.com/list", "http")
        assert isinstance(user_id, uuid.UUID)
        return {
            "token": "held-page-token",
            "live": True,
            "page_url": "https://example.com/list",
            "status": 200,
            "mode": "http",
            "fetched_at": "2026-12-23T00:00:00+00:00",
            "elapsed_ms": 12,
            "bytes": 2048,
            "items": [
                {
                    "selector": "article",
                    "count": 3,
                    "sample": "A story",
                    "fragile": False,
                    "reason": {
                        "kind": "recipe",
                        "code": "role_match",
                        "params": {"tag": "article"},
                    },
                }
            ],
        }

    monkeypatch.setattr("app.api.v1.recipes.check_rate", fake_rate)
    monkeypatch.setattr("app.api.v1.recipes.inspect_page", fake_inspect)
    response = await api.post(
        "/v1/recipes/inspect", json={"url": "https://example.com/list", "mode": "http"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token"] == "held-page-token"
    assert body["items"][0]["selector"] == "article"
    assert calls and calls[0]["scope"] == "recipe_preview"
    assert calls[0]["limit"] == 60
    assert (await api.get("/v1/recipes")).json() == []


async def test_probe_answers_the_open_page_without_a_second_fetch_or_rate(
    api: httpx.AsyncClient, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_up(api, users)

    async def forbidden_rate(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("probe must not spend the read budget")

    def fake_probe(*, token: str, recipe: dict, user_id: uuid.UUID, outline: bool = False) -> dict:
        assert token == "held-page-token"
        assert recipe == RECIPE
        assert isinstance(user_id, uuid.UUID)
        assert outline is True
        return {
            "token": token,
            "page_url": "https://example.com/list",
            "status": 200,
            "mode": "http",
            "fetched_at": "2026-12-23T00:00:00+00:00",
            "elapsed_ms": 4,
            "item_count": 1,
            "page_item_count": 1,
            "items": [
                {
                    "title": "A story",
                    "url": "https://example.com/a",
                    "body_text": "The body.",
                    "summary": "",
                    "author": "",
                    "published_at": "",
                    "image": "",
                    "found": {"title": True, "url": True},
                }
            ],
            "fields": ["title", "url"],
            "field_status": {
                "title": {"matched": 1, "total": 1},
                "url": {"matched": 1, "total": 1},
            },
            "outline": None,
        }

    monkeypatch.setattr("app.api.v1.recipes.check_rate", forbidden_rate)
    monkeypatch.setattr("app.api.v1.recipes.probe_page", fake_probe)
    response = await api.post(
        "/v1/recipes/probe",
        json={"token": "held-page-token", "recipe": RECIPE, "outline": True},
    )
    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["title"] == "A story"
    assert response.json()["field_status"]["title"] == {"matched": 1, "total": 1}


async def test_probe_contract_errors_and_expired_page(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    anonymous = await api.post("/v1/recipes/probe", json={"token": "x", "recipe": RECIPE})
    assert anonymous.status_code == 401, anonymous.text
    assert anonymous.json()["category"] == "auth"

    await sign_up(api, users)
    origin = await api.post(
        "/v1/recipes/probe",
        json={"token": "x", "recipe": RECIPE},
        headers={"origin": "https://evil.invalid"},
    )
    assert_problem(origin, 403, "origin_mismatch")

    missing = await api.post("/v1/recipes/probe", json={"recipe": RECIPE})
    body = assert_problem(missing, 422, "validation_error")
    assert body["errors"] == [{"field": "token", "code": "missing", "pointer": "/token"}]

    extra = await api.post(
        "/v1/recipes/probe", json={"token": "x", "recipe": RECIPE, "url": "https://evil.example"}
    )
    body = assert_problem(extra, 422, "validation_error")
    assert body["errors"] == [{"field": "url", "code": "extra_forbidden", "pointer": "/url"}]

    expired = await api.post(
        "/v1/recipes/probe", json={"token": "no-such-open-page", "recipe": RECIPE}
    )
    assert_problem(expired, 410, "page_expired")
