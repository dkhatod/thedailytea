"""The plugin catalog (docs/plugins.md §7, docs/schema.md §3.5).

`plugins` has no `user_id`: it belongs to the instance, like
`instance_settings`. The worker writes what it loaded; the API reads it to
build source settings forms and capability descriptors, while preview/search
loads plugin modules on demand through the host (docs/plugins.md).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.manifest_credit import valid_credit_text, valid_credit_url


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


async def get_manifest(session: AsyncSession, plugin_id: str) -> dict[str, Any] | None:
    """A loaded plugin's recorded manifest; `None` when unknown or not loaded."""
    row = await session.execute(
        text("SELECT manifest FROM plugins WHERE id = :id AND loaded"), {"id": plugin_id}
    )
    manifest = row.scalar_one_or_none()
    return manifest if isinstance(manifest, dict) else None


async def credits_for_sources(
    session: AsyncSession, *, plugin_ids: Mapping[uuid.UUID, str] | Sequence[str]
) -> dict[str, dict[str, object]]:
    """Declared `[credit]` metadata of the loaded plugins named, by plugin id.

    Opt-in and default-off: a plugin with no credit table is absent, so existing sources
    compose the same frozen snapshot as before. Revalidates the snapshot boundary: invalid
    text is omitted and an unsafe or non-http(s) URL is dropped, leaving text-only credit.
    """
    values = plugin_ids.values() if isinstance(plugin_ids, Mapping) else plugin_ids
    ids = sorted({plugin_id for plugin_id in values if plugin_id})
    if not ids:
        return {}
    rows = await session.execute(
        text(
            "SELECT id, manifest -> 'credit' AS credit FROM plugins WHERE loaded AND id = ANY(:ids)"
        ),
        {"ids": ids},
    )
    out: dict[str, dict[str, object]] = {}
    for row in rows.mappings():
        credit = row["credit"]
        if not isinstance(credit, dict):
            continue
        text_value = valid_credit_text(credit.get("text"))
        if text_value is None:
            continue
        entry: dict[str, object] = {"text": text_value}
        url = valid_credit_url(credit.get("url"))
        if url is not None:
            entry["url"] = url
        out[str(row["id"])] = entry
    return out


async def declarations_for_plugins(
    session: AsyncSession, *, plugin_ids: Mapping[uuid.UUID, str] | Sequence[str]
) -> dict[str, dict[str, object]]:
    """Closed facts/behaviour declarations of the loaded plugins named, by plugin id."""
    values = plugin_ids.values() if isinstance(plugin_ids, Mapping) else plugin_ids
    ids = sorted({plugin_id for plugin_id in values if plugin_id})
    if not ids:
        return {}
    rows = await session.execute(
        text(
            "SELECT id, manifest -> 'behaviours' AS behaviours,"
            " manifest -> 'facts_contract' AS facts_contract,"
            " manifest -> 'facts_capabilities' AS facts_capabilities"
            " FROM plugins WHERE loaded AND id = ANY(:ids)"
        ),
        {"ids": ids},
    )
    out: dict[str, dict[str, object]] = {}
    for row in rows.mappings():
        out[str(row["id"])] = {
            "behaviours": row["behaviours"],
            "facts_contract": row["facts_contract"],
            "facts_capabilities": row["facts_capabilities"],
        }
    return out


async def list_loaded(session: AsyncSession) -> list[dict[str, Any]]:
    """Every loaded plugin, as the catalog route returns it.

    `id`, `name`, `version`, config_schema, timeout_s and auth_provider."""
    rows = await session.execute(
        text(
            "SELECT id, version, manifest ->> 'name' AS name,"
            " manifest -> 'config_schema' AS schema,"
            " manifest -> 'timeout_s' AS timeout, manifest ->> 'auth_provider' AS auth_provider,"
            " manifest -> 'capabilities' AS capabilities"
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
                "capabilities": r["capabilities"] if isinstance(r["capabilities"], dict) else {},
            }
        )
    return out
