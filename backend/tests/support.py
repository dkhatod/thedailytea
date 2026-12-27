"""Shared helpers for database-backed tests.

`verify-fast` drops `slow`; only `slow` tests may skip when `TEST_DATABASE_URL` is unset, and
unmarked tests that reach the test database fail honestly.

Plain functions only: settings for a test app and row helpers tests seed and sweep; `db_server.py`
owns the disposable database, and `fixtures_db.py` (imported by `conftest.py`) owns the fixtures.
"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import PostgresDsn, SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth.passwords import hash_password
from app.export_openapi import DEAD_URL as DEAD_URL
from app.services.account_erase import erase_owned_rows
from tests.connection_settings import connection_settings
from tests.db_server import db_url

# A valid, well-above-the-minimum passphrase for fixtures. Not a credential.
TEST_PASSWORD = "correct horse battery staple"


def app_settings(
    *,
    signup_attempts_per_hour: int = 1000,
    login_attempts_per_ip_per_hour: int = 1000,
    login_attempts_per_user_per_hour: int = 1000,
    environment: Literal["development", "test", "production"] = "development",
    allowed_origins: str = "",
    connections: bool = False,
    database_url: str | None = None,
) -> Settings:
    """Settings for the app under test, built explicitly rather than from `.env`.

    `database_url` serves pure tests that never connect (`DEAD_URL`); omitted, `db_url()`
    resolves the disposable test database. Throttle limits are high unless a test passes its own.
    """
    return Settings(
        signup_attempts_per_hour=signup_attempts_per_hour,
        login_attempts_per_ip_per_hour=login_attempts_per_ip_per_hour,
        login_attempts_per_user_per_hour=login_attempts_per_user_per_hour,
        environment=environment,
        allowed_origins=allowed_origins,
        database_url=PostgresDsn(database_url or db_url()),
        database_direct_url=PostgresDsn(database_url or db_url()),
        test_database_url=None,
        secrets_key=SecretStr("k" * 32),
        **connection_settings(connections),
        telemetry=False,
    )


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
