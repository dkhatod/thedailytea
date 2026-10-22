"""Database engines and sessions (§7, §13).

Two engines, on purpose:

- **async** on `DATABASE_URL` for the API and worker. May point at a
  transaction-mode pooler (Supabase port 6543).
- **sync** on `DATABASE_DIRECT_URL` for Alembic. Migrations take a Postgres
  advisory lock, which a transaction pooler does not support (§13).

Because `DATABASE_URL` may be pooled, prepared statements are disabled on the
async engine. psycopg prepares a statement automatically after it has run
`prepare_threshold` times; a transaction pooler can hand the next execution to
a different server session, where that prepared statement does not exist. The
documented fix is `prepare_threshold=None`
(https://www.psycopg.org/psycopg3/docs/advanced/prepare.html).

This is a correctness setting, not a performance tweak. Do not re-enable it
unless the URL is known to be a direct connection.

**Windows.** psycopg's async mode cannot run on the `ProactorEventLoop` that
Windows uses by default. Anything that starts its own event loop and uses the
async engine (the worker, the test suite) must use `event_loop_factory()`.
`uvicorn --reload` already picks a selector loop on Windows.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Connection, create_engine
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings


def event_loop_factory() -> Callable[[], asyncio.AbstractEventLoop] | None:
    """The loop factory psycopg's async mode needs: a selector loop on Windows.

    `None` elsewhere means "the platform default", so passing it to
    `asyncio.run(..., loop_factory=...)` changes nothing on Linux or macOS.
    """
    return asyncio.SelectorEventLoop if sys.platform == "win32" else None


# psycopg needs an explicit driver in the URL scheme; plain "postgresql://" would
# select psycopg2, which is not installed.
ASYNC_SCHEME = "postgresql+psycopg://"
SYNC_SCHEME = "postgresql+psycopg://"


def to_async_url(url: str) -> str:
    """Return `url` with the async psycopg driver explicit.

    Idempotent: a URL that already names `psycopg` or `psycopg_async` is
    returned unchanged, so both `postgresql://` and
    `postgresql+psycopg://` inputs work.
    """
    for prefix in ("postgresql+psycopg://", "postgresql+psycopg_async://"):
        if url.startswith(prefix):
            return url
    if url.startswith("postgresql://"):
        return ASYNC_SCHEME + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        # Some providers (Heroku, Render) still hand out this legacy scheme.
        return ASYNC_SCHEME + url.removeprefix("postgres://")
    raise ValueError(
        f"unsupported database URL scheme in {url.split('://')[0]!r}; "
        "expected postgresql:// or postgres://"
    )


def to_sync_url(url: str) -> str:
    """Return `url` with the sync psycopg driver explicit. Used by Alembic."""
    for prefix in ("postgresql+psycopg://", "postgresql+psycopg_async://"):
        if url.startswith(prefix):
            return SYNC_SCHEME + url.removeprefix(prefix)
    return to_async_url(url).replace("+psycopg_async", "+psycopg")


def create_async_engine_from_settings(settings: Settings) -> AsyncEngine:
    """Build the API/worker engine.

    `prepare_threshold=None` disables prepared statements, which a
    transaction-mode pooler requires (§13).
    """
    # `timezone=UTC` pins what a timestamptz decodes to. Without it the session
    # inherits the server's TimeZone, so a slot written as 07:00 UTC came back as
    # 03:00-04:00 on a server set to America/New_York — the same instant, but
    # every comparison against a UTC datetime and every serialized payload
    # disagreed with it. app.core.schedule documents that slots are UTC; this is
    # what makes that true at the connection.
    connect_args: dict[str, Any] = {
        "prepare_threshold": None,
        "options": "-c timezone=UTC",
    }
    return create_async_engine(
        to_async_url(str(settings.database_url)),
        echo=False,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def create_sync_engine_from_settings(settings: Settings, *, url: str | None = None):
    """Build a sync engine for migrations and scripts.

    Defaults to `DATABASE_DIRECT_URL`, which bypasses a transaction pooler so
    advisory locks work (§13). Pass `url` to override (Alembic does, from
    `alembic.ini`'s `sqlalchemy.url`).
    """
    target = url if url is not None else str(settings.database_direct_url)
    # `timezone=UTC` pins what a timestamptz decodes to. Without it the session
    # inherits the server's TimeZone, so a slot written as 07:00 UTC came back as
    # 03:00-04:00 on a server set to America/New_York — the same instant, but
    # every comparison against a UTC datetime and every serialized payload
    # disagreed with it. app.core.schedule documents that slots are UTC; this is
    # what makes that true at the connection.
    connect_args: dict[str, Any] = {
        "prepare_threshold": None,
        "options": "-c timezone=UTC",
    }
    return create_engine(
        to_sync_url(target),
        echo=False,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


class Database:
    """Holds the engines and session factories for one process.

    Built from `Settings` rather than at import time, so tests can point at
    their own database and `import app.db` never touches the network.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = create_async_engine_from_settings(settings)
        self.session_factory = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def dispose(self) -> None:
        await self.engine.dispose()

    @contextmanager
    def sync_engine(self) -> Iterator[Any]:
        """A short-lived sync engine on DATABASE_DIRECT_URL (§13).

        Intended for the worker's migration check and for scripts. Not for
        request handling.
        """
        engine = create_sync_engine_from_settings(self.settings)
        try:
            yield engine
        finally:
            engine.dispose()

    @contextmanager
    def direct_connection(self) -> Iterator[Connection]:
        """A sync connection on the direct URL. Used by the migration runner."""
        with self.sync_engine() as engine, engine.connect() as connection:
            yield connection

    async def session(self) -> AsyncIterator[AsyncSession]:
        """Yield a session, rolling back on error.

        Repositories take a `user_id` scope (§7); this only manages the
        transaction boundary.
        """
        async with self.session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise


def make_session_factory(settings: Settings) -> sessionmaker[Session]:
    """A sync session factory for scripts that cannot use async (Alembic)."""
    return sessionmaker(bind=create_sync_engine_from_settings(settings))
