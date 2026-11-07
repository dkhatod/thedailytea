"""The kind vocabulary must cover every kind the app can actually see.

A plugin may declare any kind in `produces`. `kind_tags` seeds that word onto the
source. If the matcher's vocabulary lacks the word, the word stops being a kind
selector and silently becomes a whole-source selector again. These tests fail
when a new plugin kind arrives without the vocabulary being extended.
"""

from __future__ import annotations

from pathlib import Path

from app.composition.facets import DEFAULT_ASPECT
from app.composition.kinds import KIND_WORDS
from app.composition.looks import DEFAULT_LOOKS
from app.plugins.manifest import load_manifest
from app.services.sources import kind_tags

PLUGINS = Path(__file__).resolve().parents[2] / "plugins"


def _manifests() -> list[Path]:
    found = sorted(PLUGINS.glob("*/plugin.toml"))
    assert found, "no installed plugin manifests found"
    return found


def test_every_installed_plugin_kind_is_a_kind_word() -> None:
    declared: dict[str, set[str]] = {}
    for path in _manifests():
        manifest = load_manifest(path)
        kinds = set(kind_tags(manifest.produces))
        assert kinds, f"{path.parent.name} declares no kind"
        declared[path.parent.name] = kinds

    unknown = {
        plugin: kinds - KIND_WORDS for plugin, kinds in declared.items() if kinds - KIND_WORDS
    }
    assert unknown == {}, f"plugin kinds missing from KIND_WORDS: {unknown}"


def test_every_type_the_app_prints_is_a_kind_word() -> None:
    """A type the app can print must be selectable by its own name."""
    assert set(DEFAULT_LOOKS) <= KIND_WORDS
    assert set(DEFAULT_ASPECT) <= KIND_WORDS
