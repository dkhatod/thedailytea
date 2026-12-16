"""Shared helpers for database-backed tests.

`verify-fast` excludes `slow` tests (§13); the rest need a real Postgres and
skip without `TEST_DATABASE_URL`, so contributors see skips, not failures.

This module holds plain functions: settings for a test app, and the row helpers
a test seeds and sweeps with. The async fixtures (`database`, `session`,
`cleanup`) live in `fixtures_db.py`, imported by `conftest.py` so every test
module can use them without an import, and the disposable database itself
belongs to `db_server.py`.
"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import PostgresDsn, SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth.passwords import hash_password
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
) -> Settings:
    """Settings for database tests, built explicitly rather than from `.env`.

    The throttle limits are high by default so tests that sign up or log in
    many times do not trip them. Throttle tests pass a low value.
    """
    return Settings(
        signup_attempts_per_hour=signup_attempts_per_hour,
        login_attempts_per_ip_per_hour=login_attempts_per_ip_per_hour,
        login_attempts_per_user_per_hour=login_attempts_per_user_per_hour,
        environment=environment,
        allowed_origins=allowed_origins,
        database_url=PostgresDsn(db_url()),
        database_direct_url=PostgresDsn(db_url()),
        secrets_key=SecretStr("k" * 32),
        **connection_settings(connections), telemetry=False,
    )


#: Owned rows removed before the user, in dependency order. `sources.user_id` and
#: `items.user_id` do not cascade from `users`, so deleting the user first violates
#: them and the failed delete aborts the transaction — which is how a row leaks
#: into the next run.
SWEEP_OWNED = (
    "DELETE FROM note_marks WHERE user_id = ANY(:ids)",
    "DELETE FROM note_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM notes WHERE user_id = ANY(:ids)",
    "DELETE FROM item_highlights WHERE user_id = ANY(:ids)",
    # The seen-once record pins its item (ON DELETE RESTRICT), so it goes first.
    "DELETE FROM profile_item_seen WHERE user_id = ANY(:ids)",
    # Papers pin their sources and their owner, so they go before both.
    "DELETE FROM profile_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM profiles WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)


async def sweep_users(session: AsyncSession, ids: list[uuid.UUID]) -> None:
    """Delete everything the given users own, then the users themselves.

    One statement per table in `SWEEP_OWNED` order. A caller that committed a
    request (rather than relying on the session rollback) needs this: the rows
    outlive the test's transaction.
    """
    if not ids:
        return
    for statement in SWEEP_OWNED:
        await session.execute(text(statement), {"ids": ids})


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
