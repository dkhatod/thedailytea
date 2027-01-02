"""A plugin's config schema: its catalog row, else its built-in manifest."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.builtin import BUILTIN_PLUGINS_DIR
from app.repositories.plugins import get_manifest
from app.services.plugins import SettingsUnavailableError
from thedailytea_sdk.manifest import ManifestError, load_manifest


def _builtin_config_schema(plugin_id: str) -> dict[str, Any] | None:
    root = BUILTIN_PLUGINS_DIR
    if not root.is_dir():
        return None
    for child in sorted(root.iterdir()):
        manifest_path = child / "plugin.toml"
        if not manifest_path.is_file():
            continue
        try:
            manifest = load_manifest(manifest_path)
        except ManifestError:
            continue
        if manifest.id == plugin_id:
            return manifest.config_schema
    return None


async def plugin_config_schema(session: AsyncSession, plugin_id: str) -> dict[str, Any] | None:
    """The plugin's schema: its catalog row, else a built-in manifest on disk."""
    manifest = await get_manifest(session, plugin_id)
    if manifest is not None:
        schema = manifest.get("config_schema")
        return schema if isinstance(schema, dict) else None
    return _builtin_config_schema(plugin_id)


async def require_plugin_config_schema(session: AsyncSession, plugin_id: str) -> dict[str, Any]:
    schema = await plugin_config_schema(session, plugin_id)
    if schema is None:
        raise SettingsUnavailableError()
    return schema
