"""Plugin host tests (docs/plugins.md §7; TASK-0001-foundation step 6).

The host discovers plugins from built-ins then PLUGINS_DIR and never lets one
bad plugin break the worker: every failure becomes a SkippedPlugin record.
"""

from __future__ import annotations

import asyncio
import inspect
import sys
from pathlib import Path

import pytest

from app.plugins.host import LoadedPlugin, PluginHost, SkippedPlugin
from app.plugins.sdk import TypedFailure

VALID_TOML = """
id = "rss"
name = "RSS / Atom feed"
version = "1.0.0"
sdk = ">=1.0,<2.0"
produces = ["article@1"]
"""

GOOD_MODULE = """
async def fetch(ctx, config):
    return []
"""


def make_plugin(
    root: Path,
    name: str,
    *,
    toml: str = VALID_TOML,
    module: str | None = GOOD_MODULE,
) -> None:
    folder = root / name
    if module is not None:
        pkg = folder / name
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text(module, encoding="utf-8")
    else:
        folder.mkdir(parents=True)
    (folder / "plugin.toml").write_text(toml, encoding="utf-8")


@pytest.fixture()
def dirs(tmp_path: Path) -> tuple[Path, Path]:
    builtin = tmp_path / "builtin"
    builtin.mkdir()
    plugins = tmp_path / "plugins-dir"
    plugins.mkdir()
    return builtin, plugins


def test_empty_directories_yield_nothing(dirs: tuple[Path, Path]) -> None:
    loaded, skipped = PluginHost(dirs[0], dirs[1]).discover()
    assert loaded == []
    assert skipped == []


def test_good_plugin_loads(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(builtin, "rss")
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert skipped == []
    assert len(loaded) == 1
    p: LoadedPlugin = loaded[0]
    assert p.manifest.id == "rss"
    assert p.source == "builtin"
    assert inspect.iscoroutinefunction(p.module.fetch)


def test_builtins_scan_before_plugins_dir(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(builtin, "rss")
    make_plugin(plugins, "web_scrape", toml=VALID_TOML.replace('id = "rss"', 'id = "web_scrape"'))
    loaded, _ = PluginHost(builtin, plugins).discover()
    assert [p.manifest.id for p in loaded] == ["rss", "web_scrape"]


def test_plugins_dir_none_scans_builtins_only(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(plugins, "rss")
    loaded, skipped = PluginHost(builtin).discover()
    assert loaded == []
    assert skipped == []


def test_bad_manifest_is_skipped_not_fatal(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(builtin, "broken", toml='id = ")\n')  # invalid toml
    make_plugin(builtin, "rss")
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert [p.manifest.id for p in loaded] == ["rss"]
    assert len(skipped) == 1
    s: SkippedPlugin = skipped[0]
    assert s.name == "broken"
    assert s.source == "builtin"
    assert "unreadable" in s.reason


def test_bad_sdk_range_is_skipped_not_fatal(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(builtin, "old", toml=VALID_TOML.replace('sdk = ">=1.0,<2.0"', 'sdk = ">=2.0"'))
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert loaded == []
    assert len(skipped) == 1
    assert "sdk_incompatible" in skipped[0].reason


def test_missing_fetch_entry_is_skipped_not_fatal(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(builtin, "nofetch", module="VALUE = 1\n")
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert loaded == []
    assert len(skipped) == 1
    assert "fetch" in skipped[0].reason


def test_fetch_must_be_async(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(builtin, "sync", module="def fetch(ctx, config):\n    return []\n")
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert loaded == []
    assert len(skipped) == 1
    assert "async" in skipped[0].reason


def test_a_module_level_dataclass_does_not_break_the_import(dirs: tuple[Path, Path]) -> None:
    """The host must register the module in `sys.modules` before executing it.

    Without that, `@dataclass` (and any library that looks its own module up)
    raises AttributeError during import, and the host silently skips a plugin
    that is perfectly fine. The first-party all_events plugin is the case that
    caught it.
    """
    builtin, plugins = dirs
    make_plugin(
        builtin,
        "rss",
        module=(
            "from dataclasses import dataclass\n"
            "@dataclass(frozen=True)\n"
            "class Cfg:\n"
            "    city: str\n"
            "async def fetch(ctx, config):\n"
            "    return [Cfg('x')]\n"
        ),
    )
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert skipped == []
    assert len(loaded) == 1
    assert loaded[0].module.__name__ in sys.modules


def test_non_plugin_directories_are_ignored(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    (builtin / "not-a-plugin").mkdir()
    (builtin / "readme.md").write_text("hi", encoding="utf-8")
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert loaded == []
    assert skipped == []


def test_duplicate_id_builtin_wins(dirs: tuple[Path, Path]) -> None:
    builtin, plugins = dirs
    make_plugin(builtin, "rss")
    make_plugin(plugins, "rss-shadow")  # same id "rss"
    loaded, skipped = PluginHost(builtin, plugins).discover()
    assert [p.manifest.id for p in loaded] == ["rss"]
    assert loaded[0].source == "builtin"
    assert len(skipped) == 1
    assert skipped[0].name == "rss-shadow"
    assert "duplicate" in skipped[0].reason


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
