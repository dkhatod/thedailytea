"""The plugin catalog the API reads (docs/plugins.md §7).

The worker loads plugin code; the API never does. So the worker records each
loaded manifest — config schema included — in `plugins`, and the API builds
settings forms from that row.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.plugins.sdk import PluginManifest
from app.repositories.plugins import get_config_schema, upsert_loaded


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


async def config_schema_for(session: AsyncSession, plugin_id: str) -> dict[str, Any]:
    """The plugin's config schema, or `SettingsUnavailableError`."""
    schema = await get_config_schema(session, plugin_id)
    if schema is None:
        raise SettingsUnavailableError()
    return schema
