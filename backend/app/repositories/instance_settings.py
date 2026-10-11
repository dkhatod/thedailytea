"""Instance-level settings (docs/data-model.md §2).

`instance_settings` has no `user_id`: it belongs to the instance, not a user.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_setting(session: AsyncSession, key: str) -> Any | None:
    """The JSON value stored under `key`, or `None` when the key is unset."""
    row = await session.execute(
        text("SELECT value FROM instance_settings WHERE key = :key"), {"key": key}
    )
    return row.scalar_one_or_none()
