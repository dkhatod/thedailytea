"""Shared helpers for database-backed tests.

`verify-fast` excludes anything marked `slow` (§13), so every test here runs
against a real Postgres and skips when `TEST_DATABASE_URL` is unset. A
contributor without a database sees skips, not failures.

This module holds plain functions. The async fixtures (`database`, `session`,
`cleanup`) live in `conftest.py` so every test module can use them without an
import.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Literal

import pytest
from pydantic import PostgresDsn, SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth.passwords import hash_password

# A valid, well-above-the-minimum passphrase for fixtures. Not a credential.
TEST_PASSWORD = "correct horse battery staple"

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"


def db_url() -> str:
    """The disposable test database (`.env`: `TEST_DATABASE_URL`).

    Read through `Settings` rather than `os.environ` so that `.env` is honoured
    and the value is validated as a Postgres URL. Skips when unset: a
    contributor without a database should see skips, not failures (§1).
    """
    # conftest chdir's into a temp directory and strips DATABASE_* to isolate
    # tests from the developer's shell. Point at the real .env.
    url = os.environ.get("TEST_DATABASE_URL")
    if not url and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith("TEST_DATABASE_URL="):
                url = line.split("=", 1)[1].strip()
                break
    if not url:
        pytest.skip("no TEST_DATABASE_URL (set it to a disposable Postgres)")
    return str(PostgresDsn(url))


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
        # A Spotify app and our address, so Connect Spotify is offered (the fake
        # in `tests/spotify_fake.py` stands in for Spotify).
        public_base_url="http://127.0.0.1:5173" if connections else None,
        spotify_client_id="test-client-id" if connections else None,
        spotify_client_secret=SecretStr("test-client-secret") if connections else None,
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
