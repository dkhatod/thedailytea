"""The host discovers the repo's real first-party plugins, not just fixtures."""

from __future__ import annotations

import asyncio
from pathlib import Path

from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure

REPO_ROOT = Path(__file__).resolve().parents[2]

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_repo_builtin_rss_plugin_loads() -> None:
    """The host loads the repo's first-party plugins, and a bad config is a
    typed failure, not an exception. Parsing is covered in test_plugin_rss.py
    and test_plugin_substack.py."""
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    assert [p.manifest.id for p in loaded] == [
        "all_events",
        "anilist",
        "google_news",
        "rss",
        "spotify",
        "substack",
        "web_recipe",
        "youtube",
    ]
    for plugin in (p for p in loaded if p.manifest.id in ("rss", "substack")):
        assert plugin.manifest.produces == ("article@1",)
        result = asyncio.run(plugin.module.fetch(None, {}))
        assert isinstance(result, TypedFailure)
        assert result.kind == "schema_violation"
