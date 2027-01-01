"""Unscoped login account read (docs/auth-and-api.md §1).

Signup and login have no user_id yet; the login read finds the account by
username and treats an existing live paper as past first-run onboarding, so a
restored or cleared paper opens Home instead of onboarding.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession


async def load_account_row(session: AsyncSession, username: str) -> RowMapping | None:
    row = await session.execute(
        text(
            "SELECT id, username, timezone, role, password_hash,"
            "       disabled_at IS NOT NULL AS disabled,"
            "       (onboarded_at IS NOT NULL OR EXISTS ("
            "         SELECT 1 FROM papers p"
            "         WHERE p.user_id = users.id AND p.archived_at IS NULL"
            "       )) AS onboarded"
            " FROM users WHERE username = :username"
        ),
        {"username": username},
    )
    return row.mappings().first()
