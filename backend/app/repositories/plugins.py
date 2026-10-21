"""The plugin catalog (docs/plugins.md §7, docs/schema.md §3.5).

`plugins` has no `user_id`: it belongs to the instance, like
`instance_settings`. The worker writes what it loaded; the API reads it to
build source settings forms, because the API never imports plugin code.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def upsert_loaded(
    session: AsyncSession, *, plugin_id: str, version: str, manifest: dict[str, Any]
) -> None:
    """Record a plugin the worker loaded, replacing what the last scan wrote."""
    await session.execute(
        text(
            "INSERT INTO plugins (id, version, manifest, loaded, error, scanned_at)"
            " VALUES (:id, :version, CAST(:manifest AS jsonb), true, NULL, now())"
            " ON CONFLICT (id) DO UPDATE SET version = EXCLUDED.version,"
            " manifest = EXCLUDED.manifest, loaded = true, error = NULL, scanned_at = now()"
        ),
        {"id": plugin_id, "version": version, "manifest": json.dumps(manifest)},
    )


async def get_config_schema(session: AsyncSession, plugin_id: str) -> dict[str, Any] | None:
    """A loaded plugin's parsed config schema; `None` when unknown or absent."""
    row = await session.execute(
        text("SELECT manifest -> 'config_schema' FROM plugins WHERE id = :id AND loaded"),
        {"id": plugin_id},
    )
    schema = row.scalar_one_or_none()
    return schema if isinstance(schema, dict) else None
