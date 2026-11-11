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


async def get_manifest(session: AsyncSession, plugin_id: str) -> dict[str, Any] | None:
    """A loaded plugin's recorded manifest; `None` when unknown or not loaded."""
    row = await session.execute(
        text("SELECT manifest FROM plugins WHERE id = :id AND loaded"), {"id": plugin_id}
    )
    manifest = row.scalar_one_or_none()
    return manifest if isinstance(manifest, dict) else None


async def list_loaded(session: AsyncSession) -> list[dict[str, Any]]:
    """Every loaded plugin, as the catalog route returns it.

    `id`, `name`, `version`, the `config_schema` the setup and settings forms
    are generated from, and the plugin's own fetch budget (`timeout_s`)."""
    rows = await session.execute(
        text(
            "SELECT id, version, manifest ->> 'name' AS name,"
            " manifest -> 'config_schema' AS schema,"
            " manifest -> 'timeout_s' AS timeout,"
            " manifest ->> 'auth_provider' AS auth_provider"
            " FROM plugins WHERE loaded ORDER BY id"
        )
    )
    out = []
    for r in rows.mappings():
        schema = r["schema"]
        timeout = r["timeout"]
        out.append(
            {
                "id": r["id"],
                "name": r["name"] or r["id"],
                "version": r["version"],
                "config_schema": schema if isinstance(schema, dict) else {},
                "timeout_s": timeout if isinstance(timeout, int) else None,
                "auth_provider": r["auth_provider"],
            }
        )
    return out
