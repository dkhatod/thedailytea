"""The declarative web adapter maps recipe fields to `article@1` items."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from app.plugins.host import PluginHost
from thedailytea_sdk.recipe import recipe_from_config
from thedailytea_sdk.sdk import ScrapedItem, ScrapedPage, TypedFailure

REPO_ROOT = Path(__file__).resolve().parents[2]

FIELDS: dict[str, dict[str, object]] = {
    "title": {"selector": "h2"},
    "url": {"selector": "a", "attr": "href"},
    "body": {"selector": ".body", "html": True},
    "summary": {"selector": ".summary"},
    "author": {"selector": ".byline"},
    "published_at": {"selector": "time", "attr": "datetime"},
    "image": {"selector": "img", "attr": "src"},
}

CONFIG: dict[str, object] = {
    "url": "https://example.com/list",
    "items": "article",
    "fields": FIELDS,
}


@pytest.fixture(scope="module")
def web_recipe():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(plugin for plugin in loaded if plugin.manifest.id == "web_recipe")


@dataclass
class FakeCtx:
    page: ScrapedPage

    async def scrape(self, recipe):
        return self.page


async def test_recipe_becomes_an_article_with_a_converted_body(web_recipe) -> None:
    page = ScrapedPage(
        url="https://example.com/list",
        status=200,
        items=(
            ScrapedItem(
                fields={
                    "title": "A story",
                    "url": "/a-story",
                    "body": "<p>First paragraph.</p><p>Second.</p>",
                    "summary": "A short deck.",
                    "author": "A writer",
                    "published_at": "2026-11-09T10:00:00+00:00",
                    "image": "/cover.png",
                }
            ),
        ),
    )
    items = await web_recipe.module.fetch(FakeCtx(page), CONFIG)
    assert len(items) == 1
    item = items[0]
    assert item["type"] == "article"
    assert item["schema_version"] == 1
    assert item["url"] == "https://example.com/a-story"
    assert item["external_id"] == "https://example.com/a-story"
    assert item["published_at"].isoformat() == "2026-11-09T10:00:00+00:00"
    assert [block["kind"] for block in item["payload"]["body"]] == ["paragraph", "paragraph"]
    assert item["payload"]["summary"] == "A short deck."
    assert item["payload"]["author"] == "A writer"
    assert item["payload"]["image"] == {"url": "https://example.com/cover.png"}


async def test_a_recipe_can_use_an_explicit_external_id(web_recipe) -> None:
    config = {
        **CONFIG,
        "fields": {**FIELDS, "external_id": {"selector": "[data-id]", "attr": "data-id"}},
    }
    page = ScrapedPage(
        url="https://example.com/list",
        status=200,
        items=(ScrapedItem(fields={"title": "T", "url": "/t", "external_id": "stable-1"}),),
    )
    items = await web_recipe.module.fetch(FakeCtx(page), config)
    assert items[0]["external_id"] == "stable-1"


def test_recipe_rejects_an_unknown_field() -> None:
    bad: dict[str, object] = {
        **CONFIG,
        "fields": {**FIELDS, "price": {"selector": ".price"}},
    }
    result = recipe_from_config(bad)
    assert isinstance(result, TypedFailure)
    assert result.kind == "schema_violation"


def test_recipe_requires_title_and_url() -> None:
    bad: dict[str, object] = {**CONFIG, "fields": {"summary": {"selector": ".summary"}}}
    result = recipe_from_config(bad)
    assert isinstance(result, TypedFailure)
    assert "title" in result.detail and "url" in result.detail
