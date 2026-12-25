"""The plugin catalog the API reads (docs/plugins.md §7).

The worker records each loaded manifest — config schema included — in
`plugins`, and the API builds settings forms and capability descriptors from
that row. Preview and name search additionally load built-in and `PLUGINS_DIR`
plugin modules on demand through the plugin host, with bounded timeouts and no
database handle (docs/plugins.md).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.plugins.sdk import PluginManifest
from app.repositories.plugins import get_manifest, list_loaded, upsert_loaded
from app.services.source_capabilities import capabilities_from_manifest


class SettingsUnavailableError(AppError):
    """The source's plugin has no recorded config schema.

    The worker writes the catalog at start-up, so this usually means it has
    not run since the plugin was added or changed.
    """

    code = "settings_unavailable"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("settings for this source are not available")


async def record_loaded_plugins(session: AsyncSession, manifests: Iterable[PluginManifest]) -> None:
    """Write each loaded plugin's manifest to the catalog. The caller commits."""
    for manifest in manifests:
        await upsert_loaded(
            session,
            plugin_id=manifest.id,
            version=manifest.version,
            manifest=dataclasses.asdict(manifest),
        )


async def plugin_detail(session: AsyncSession) -> list[dict[str, Any]]:
    """Every loaded plugin, as the catalog route lists it: id, name, version,
    the config schema the setup card renders, and the fetch budget. An empty
    list is a valid answer: the worker has not written the catalog yet."""
    rows = await list_loaded(session)
    for row in rows:
        row["capabilities"] = capabilities_from_manifest(row).model_dump(mode="json")
    return rows


class PluginUnknownError(AppError):
    """The catalog has no loaded plugin with this id."""

    code = "plugin_unknown"
    http_status = 404

    def __init__(self, plugin_id: str) -> None:
        super().__init__(f"no loaded plugin named {plugin_id!r}")


async def catalog_entry(session: AsyncSession, plugin_id: str) -> dict[str, Any]:
    """The loaded plugin's manifest row, or `PluginUnknownError`.

    What the setup card reads: the name and the config schema the form is
    generated from. Preview also reads this row before loading the plugin module
    on demand through the host (docs/plugins.md §7).
    """
    manifest = await get_manifest(session, plugin_id)
    if manifest is None:
        raise PluginUnknownError(plugin_id)
    return manifest


async def plugin_timeout_s(session: AsyncSession, plugin_id: str) -> float | None:
    """The plugin's own fetch budget from its manifest, or None when unknown.

    The caller that waits for a first fetch uses this as the honest upper
    bound instead of one fixed number for every plugin (a walled render costs
    an order of magnitude more than a feed read).
    """
    manifest = await get_manifest(session, plugin_id)
    if manifest is None:
        return None
    timeout = manifest.get("timeout_s")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0:
        return None
    return float(timeout)
