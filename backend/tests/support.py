"""Shared helpers for database-backed tests.

`verify-fast` excludes `slow` tests (§13); the rest need a real Postgres and
skip without `TEST_DATABASE_URL`, so contributors see skips, not failures.

This module holds plain row helpers and re-exports app settings; the async
fixtures (`database`, `session`, `cleanup`) live in `fixtures_db.py`, imported
by `conftest.py` so every test module can use them without an import, and the
disposable database itself belongs to `db_server.py`.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.passwords import hash_password
from app.services.account_erase import erase_owned_rows
from tests.app_settings import app_settings

__all__ = ["TEST_PASSWORD", "app_settings", "erase_owned_rows", "make_user", "sweep_users"]

TEST_PASSWORD = "correct horse battery staple"


async def sweep_users(session: AsyncSession, ids: list[uuid.UUID]) -> None:
    await erase_owned_rows(session, user_ids=ids)


async def make_user(
    session: AsyncSession,
    *,
    username: str | None = None,
    password: str = TEST_PASSWORD,
    role: str = "user",
) -> uuid.UUID:
    """Insert a user and return its id. The caller owns cleanup."""
    username = username or f"u{uuid.uuid4().hex[:12]}"
    row = await session.execute(
        text("INSERT INTO users (username, password_hash, role) VALUES (:u, :h, :r) RETURNING id"),
        {"u": username, "h": hash_password(password), "r": role},
    )
    await session.flush()
    return row.scalar_one()
