"""A recipe preview reads one page and stores nothing (ADR-0069)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2 as httpx
import pytest

from app.services import recipe_preview
from app.services.recipe_preview import RecipePreviewError, preview_recipe

RECIPE = {
    "url": "https://example.com/news",
    "items": "article",
    "fields": {
        "title": {"selector": "h2"},
        "url": {"selector": "a", "attr": "href"},
        "body": {"selector": ".body", "html": True},
        "author": {"selector": ".byline", "required": False},
    },
}

HTML = """
<html><body>
  <article>
    <h2>First story</h2>
    <a href="/first">Read</a>
    <div class="body"><p>First <strong>paragraph</strong>.</p></div>
    <span class="byline">Ada</span>
  </article>
  <article>
    <h2>Second story</h2>
    <a href="/second">Read</a>
    <div class="body"><p>Second paragraph.</p></div>
    <span class="byline">Grace</span>
  </article>
  <article>
    <h2>Third story</h2>
    <a href="/third">Read</a>
    <div class="body"><p>Third paragraph.</p></div>
    <span class="byline">Linus</span>
  </article>
  <article>
    <h2>Fourth story</h2>
    <a href="/fourth">Read</a>
    <div class="body"><p>Fourth paragraph.</p></div>
    <span class="byline">Margaret</span>
  </article>
</body></html>
"""


def _client(handler: httpx.MockTransport) -> object:
    @asynccontextmanager
    async def build(**_: object) -> AsyncIterator[httpx.AsyncClient]:
        async with httpx.AsyncClient(transport=handler) as client:
            yield client

    return build


async def test_a_preview_returns_the_first_three_items_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://example.com/news"
        return httpx.Response(200, text=HTML, request=request)

    monkeypatch.setattr(recipe_preview, "build_client", _client(httpx.MockTransport(handler)))
    result = await preview_recipe(RECIPE)
    assert result["item_count"] == 3
    assert [item["title"] for item in result["items"]] == [
        "First story",
        "Second story",
        "Third story",
    ]
    first = result["items"][0]
    assert first["url"] == "https://example.com/first"
    assert first["body_text"] == "First paragraph."
    assert first["author"] == "Ada"
    assert first["found"] == {"title": True, "url": True, "body": True, "author": True}
    assert result["fields"] == ["title", "url", "body", "author"]
    assert result["mode"] == "http"
    assert result["status"] == 200


async def test_a_preview_keeps_missing_optional_fields_out_of_the_found_map(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text='<article><h2>Only title</h2><a href="/only">Read</a></article>',
            request=request,
        )

    monkeypatch.setattr(recipe_preview, "build_client", _client(httpx.MockTransport(handler)))
    result = await preview_recipe(RECIPE)
    assert result["item_count"] == 0


async def test_an_invalid_recipe_never_touches_the_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, text=HTML, request=request)

    monkeypatch.setattr(recipe_preview, "build_client", _client(httpx.MockTransport(handler)))
    with pytest.raises(RecipePreviewError):
        await preview_recipe({"url": "not a url", "items": "article", "fields": {}})
    assert called is False
