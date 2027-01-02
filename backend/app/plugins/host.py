"""Plugin discovery and loading (docs/plugins.md §7; TASK-0001-foundation step 6).

The worker scans built-in plugins first, then `PLUGINS_DIR` when the operator
configured it. A plugin that fails to load appears as a `SkippedPlugin` with a
reason and is skipped — never fatal. The host writes nothing to the database
here; step 9's worker records these into the `plugins` table.
"""

from __future__ import annotations

import importlib.util
import inspect
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from thedailytea_sdk.manifest import ManifestError, load_manifest
from thedailytea_sdk.sdk import PluginManifest

_BUILTIN = "builtin"
_PLUGINS_DIR = "plugins_dir"


@dataclass(frozen=True)
class LoadedPlugin:
    """A plugin that validated and imported cleanly."""

    manifest: PluginManifest
    module: ModuleType  # exposes `async fetch(ctx, config) -> FetchResult`
    source: str  # "builtin" | "plugins_dir"
    path: Path


@dataclass(frozen=True)
class SkippedPlugin:
    """A plugin directory that failed to load, with the reason to display.

    `name` is the directory name because a failed plugin may not even have a
    readable manifest, let alone an `id`.
    """

    name: str
    source: str
    reason: str


class PluginHost:
    """Discovers and loads plugins from a built-in dir and, optionally, PLUGINS_DIR."""

    def __init__(self, builtin_dir: Path, plugins_dir: Path | None = None) -> None:
        self._builtin = builtin_dir
        self._plugins_dir = plugins_dir

    def discover(self) -> tuple[list[LoadedPlugin], list[SkippedPlugin]]:
        """Scan both roots. Returns (loaded, skipped); order is deterministic."""
        loaded: list[LoadedPlugin] = []
        skipped: list[SkippedPlugin] = []
        seen_ids: set[str] = set()
        for source, root in ((_BUILTIN, self._builtin), (_PLUGINS_DIR, self._plugins_dir)):
            if root is None or not root.is_dir():
                continue
            for child in sorted(root.iterdir()):
                if not child.is_dir() or not (child / "plugin.toml").is_file():
                    continue  # not a plugin folder
                try:
                    manifest = load_manifest(child / "plugin.toml")
                except ManifestError as e:
                    skipped.append(SkippedPlugin(child.name, source, f"{e.kind}: {e.detail}"))
                    continue
                if manifest.id in seen_ids:
                    skipped.append(
                        SkippedPlugin(
                            child.name, source, f"duplicate_id: {manifest.id!r} already loaded"
                        )
                    )
                    continue
                plugin = self._load_module(child, manifest, source)
                if plugin is None:
                    skipped.append(
                        SkippedPlugin(
                            child.name,
                            source,
                            f"no fetch entry: {manifest.id!r} module has no async fetch()",
                        )
                    )
                    continue
                seen_ids.add(manifest.id)
                loaded.append(plugin)
        return loaded, skipped

    def _load_module(
        self, folder: Path, manifest: PluginManifest, source: str
    ) -> LoadedPlugin | None:
        """Import `<folder>/<id>/__init__.py`; return the plugin or None.

        A module that imports or executes and fails is caught here: an
        operator plugin crashing at import must not take down the worker.
        """
        init = folder / manifest.id / "__init__.py"
        if not init.is_file():
            return None
        module_name = f"tdt_plugin.{manifest.id}.{source}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, init)
            if spec is None or spec.loader is None:
                return None
            module = importlib.util.module_from_spec(spec)
            # Register before executing: a module-level `@dataclass` (or any
            # library that looks its own module up in `sys.modules`) raises
            # AttributeError otherwise, and the host would silently skip an
            # otherwise fine plugin.
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
        except Exception:
            sys.modules.pop(module_name, None)
            return None
        fetch = getattr(module, "fetch", None)
        if not callable(fetch) or not inspect.iscoroutinefunction(fetch):
            return None
        return LoadedPlugin(manifest=manifest, module=module, source=source, path=folder)
