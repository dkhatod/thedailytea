"""Loaded plugin manifest reads for the Extensions catalog.

The `plugins` table is instance-scoped; the evidence catalog groups a source
plugin's manifest into the package read model without exposing plugin code.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def list_manifests(session: AsyncSession) -> list[dict[str, Any]]:
    """Every loaded plugin's recorded manifest, ordered by id."""
    rows = await session.execute(
        text("SELECT id, version, manifest FROM plugins WHERE loaded ORDER BY id")
    )
    return [
        {
            "id": row["id"],
            "version": row["version"],
            "manifest": row["manifest"] if isinstance(row["manifest"], dict) else {},
        }
        for row in rows.mappings()
    ]
