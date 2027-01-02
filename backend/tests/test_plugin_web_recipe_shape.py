"""A declarative recipe maps its method and panel to typed payload values.

Split from `test_plugin_web_recipe.py` to keep that file inside its ceiling;
ADR-0097 decision 22: the plugin states the values, the facts adapter types them.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from app.plugins.host import PluginHost
from thedailytea_sdk.sdk import ScrapedItem, ScrapedPage

REPO_ROOT = Path(__file__).resolve().parents[2]

FIELDS: dict[str, dict[str, object]] = {
    "title": {"selector": "h2"},
    "url": {"selector": "a", "attr": "href"},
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


async def test_a_recipe_maps_its_method_and_panel_to_typed_payload_values(web_recipe) -> None:
    """ADR-0097 decision 22: the plugin states the values, the facts adapter types them."""
    config = {
        **CONFIG,
        "fields": {
            **FIELDS,
            "steps": {"selector": ".method", "html": True},
            "ingredients": {"selector": ".ingredients", "html": True},
            "yield": {"selector": ".yield"},
            "total_time": {"selector": ".time"},
            "source_name": {"selector": ".site"},
        },
    }
    page = ScrapedPage(
        url="https://example.com/list",
        status=200,
        items=(
            ScrapedItem(
                fields={
                    "title": "A loaf",
                    "url": "/loaf",
                    "steps": "<ol><li>Heat the oven.</li><li>Bake.</li></ol>",
                    "ingredients": "<ul><li>Flour</li></ul>",
                    "yield": "1 loaf",
                    "total_time": "1 hr 30 min",
                    "source_name": "A Kitchen",
                }
            ),
        ),
    )
    item = (await web_recipe.module.fetch(FakeCtx(page), config))[0]
    assert item["payload"]["shape"] == "procedure"
    assert item["payload"]["steps"] == ["Heat the oven.", "Bake."]
    assert item["payload"]["ingredients"] == ["Flour"]
    assert (item["payload"]["yield"], item["payload"]["total_time"]) == ("1 loaf", "1 hr 30 min")
    assert item["payload"]["source_name"] == "A Kitchen"
