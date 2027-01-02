"""The host discovers the repo's real first-party plugins, not just fixtures."""

from __future__ import annotations

import asyncio
from pathlib import Path

from app.plugins.host import PluginHost
from thedailytea_sdk.sdk import TypedFailure

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_repo_builtin_rss_plugin_loads() -> None:
    """The host loads every first-party plugin folder, and a bad config is a
    typed failure, not an exception. Parsing is covered in test_plugin_rss.py
    and test_plugin_substack.py."""
    plugins_dir = REPO_ROOT / "plugins"
    expected = sorted(path.parent.name for path in plugins_dir.glob("*/plugin.toml"))
    assert expected, "no first-party plugins found"
    loaded, skipped = PluginHost(plugins_dir).discover()
    assert skipped == []
    assert [p.manifest.id for p in loaded] == expected
    for plugin in (p for p in loaded if p.manifest.id in ("rss", "substack")):
        assert plugin.manifest.produces == ("article@1",)
        result = asyncio.run(plugin.module.fetch(None, {}))
        assert isinstance(result, TypedFailure)
        assert result.kind == "schema_violation"
