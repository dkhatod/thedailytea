"""The host-owned recipe resolver (ADR-0069), without a network or browser."""

from __future__ import annotations

import httpx2 as httpx
import pytest

from app.fetch.scrape import ScrapeError, ScrapeService
from app.plugins.sdk import RenderedPage, ScrapeField, ScrapeRecipe

HTML = """
<html><body>
  <article class="story">
    <h2>First story</h2>
    <a class="link" href="/first">Read</a>
    <div class="body"><p>One.</p><p>Two.</p></div>
  </article>
  <article class="story">
    <h2>Second story</h2>
    <a class="link" href="/second">Read</a>
    <div class="body"><p>Three.</p></div>
  </article>
</body></html>
"""


def _client(html: str = HTML, status: int = 200) -> httpx.AsyncClient:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text=html, request=request)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _recipe(**overrides) -> ScrapeRecipe:
    values = {
        "url": "https://example.com/list",
        "items": "article.story",
        "fields": {
            "title": ScrapeField("h2"),
            "url": ScrapeField("a.link", attr="href"),
            "body": ScrapeField(".body", html=True),
        },
    }
    values.update(overrides)
    return ScrapeRecipe(**values)


async def test_recipe_resolves_text_attr_and_html_fields() -> None:
    async with _client() as http:
        page = await ScrapeService(http=http).scrape(_recipe())
    assert page.url == "https://example.com/list"
    assert [item.fields["title"] for item in page.items] == ["First story", "Second story"]
    assert [item.fields["url"] for item in page.items] == ["/first", "/second"]
    assert "<p>One.</p>" in page.items[0].fields["body"]


async def test_a_required_missing_field_drops_the_item() -> None:
    fields = {"title": ScrapeField("h2"), "url": ScrapeField("a.missing", attr="href")}
    async with _client() as http:
        page = await ScrapeService(http=http).scrape(_recipe(fields=fields))
    assert page.items == ()


async def test_limit_is_enforced_by_the_host() -> None:
    async with _client() as http:
        page = await ScrapeService(http=http).scrape(_recipe(limit=1))
    assert len(page.items) == 1


async def test_a_bad_selector_is_a_parse_error() -> None:
    async with _client() as http:
        with pytest.raises(ScrapeError) as raised:
            await ScrapeService(http=http).scrape(_recipe(items="article["))
    assert raised.value.kind == "parse_error"


async def test_http_status_uses_the_shared_failure_vocabulary() -> None:
    async with _client(status=403) as http:
        with pytest.raises(ScrapeError) as raised:
            await ScrapeService(http=http).scrape(_recipe())
    assert raised.value.kind == "auth_required"


async def test_render_mode_uses_the_render_capability() -> None:
    async def render(url: str) -> RenderedPage:
        return RenderedPage(html=HTML, final_url=url, status=200)

    async with _client(html="ignored") as http:
        page = await ScrapeService(http=http, render=render).scrape(_recipe(mode="render"))
    assert len(page.items) == 2
