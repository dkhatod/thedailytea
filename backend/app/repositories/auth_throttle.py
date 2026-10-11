"""Attempt counters (docs/auth-and-api.md §1).

Not user-scoped: a signup has no user yet. Rows hold a hashed client key and a
count, nothing else.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def record_attempt(
    session: AsyncSession,
    *,
    scope: str,
    key: str,
    window_start: dt.datetime,
    purge_before: dt.datetime,
) -> int:
    """Count one attempt in the window and return the new total.

    One upsert, so concurrent attempts cannot both read the same count. Expired
    windows are purged in the same call, which keeps the table small.
    """
    await session.execute(
        text("DELETE FROM auth_throttle WHERE window_start < :purge_before"),
        {"purge_before": purge_before},
    )
    row = await session.execute(
        text(
            "INSERT INTO auth_throttle (scope, key, window_start, attempts)"
            " VALUES (:scope, :key, :window_start, 1)"
            " ON CONFLICT (scope, key, window_start)"
            " DO UPDATE SET attempts = auth_throttle.attempts + 1"
            " RETURNING attempts"
        ),
        {"scope": scope, "key": key, "window_start": window_start},
    )
    return int(row.scalar_one())
