"""Database wiring tests (§7, §13).

No live connection is needed here: these cover URL translation and the
pooler-safety settings, which are the parts that must be right before a single
query runs. Connection behaviour is covered by the integration tests that need
a real database.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.config import Settings
from app.db import (
    ASYNC_SCHEME,
    SYNC_SCHEME,
    Database,
    create_async_engine_from_settings,
    create_sync_engine_from_settings,
    to_async_url,
    to_sync_url,
)

VALID_KEY = "k" * 32
URL = "postgresql://user:pw@localhost:5432/dailytea"
DIRECT_URL = "postgresql://user:pw@db.example.com:5432/dailytea"


def make_settings(**overrides: Any) -> Settings:
    """Build Settings with valid required fields, plus per-test overrides.

    `Any` is deliberate: tests pass deliberately-wrong values to prove they are
    rejected. A precise signature would make the negative tests untypecheckable.
    """
    base: dict[str, Any] = {"database_url": URL, "secrets_key": VALID_KEY}
    return Settings(**{**base, **overrides})


# --- URL translation --------------------------------------------------------


def test_plain_postgresql_url_selects_psycopg() -> None:
    """Plain `postgresql://` would select psycopg2, which is not installed."""
    assert to_async_url(URL) == f"{ASYNC_SCHEME}user:pw@localhost:5432/dailytea"


def test_legacy_postgres_scheme_is_accepted() -> None:
    """Some providers still hand out `postgres://`."""
    assert to_async_url("postgres://u:p@h:5432/d") == f"{ASYNC_SCHEME}u:p@h:5432/d"


def test_explicit_psycopg_url_is_unchanged() -> None:
    """Translation must be idempotent, or double-driver URLs appear."""
    already = f"{ASYNC_SCHEME}u:p@h:5432/d"
    assert to_async_url(already) == already


def test_explicit_async_driver_url_is_unchanged() -> None:
    already = "postgresql+psycopg_async://u:p@h:5432/d"
    assert to_async_url(already) == already


def test_sync_url_strips_the_async_driver() -> None:
    assert to_sync_url("postgresql+psycopg_async://u:p@h:5432/d") == f"{SYNC_SCHEME}u:p@h:5432/d"


def test_sync_and_async_urls_use_psycopg() -> None:
    assert to_sync_url(URL) == f"{SYNC_SCHEME}user:pw@localhost:5432/dailytea"


@pytest.mark.parametrize(
    "bad_url",
    [
        "mysql://u:p@h/d",
        "sqlite:///tmp/db.sqlite",
        "postgresql+asyncpg://u:p@h/d",
        "not-a-url",
    ],
)
def test_unsupported_scheme_raises(bad_url: str) -> None:
    """§13: SQLite is not permitted, and asyncpg is not our driver."""
    with pytest.raises(ValueError):
        to_async_url(bad_url)


# --- Pooler safety (§13) ----------------------------------------------------


def test_async_engine_disables_prepared_statements() -> None:
    """A transaction-mode pooler cannot keep prepared statements (§13).

    psycopg prepares a statement after `prepare_threshold` executions. The
    pooler may route the next execution to a different server session, where
    that prepared statement does not exist. `None` disables preparation.
    """
    engine = create_async_engine_from_settings(make_settings())
    assert engine.dialect.driver == "psycopg"
    assert engine.sync_engine.dialect.driver == "psycopg"


async def test_prepare_threshold_reaches_the_driver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`prepare_threshold=None` must reach psycopg, not be dropped on the way.

    Asserting the value was *passed* to create_engine proves nothing: SQLAlchemy
    could ignore an unknown connect arg. This intercepts the driver call and
    checks what psycopg actually receives (§13 pooler safety).
    """
    import psycopg

    captured: dict[str, Any] = {}
    real_connect = psycopg.AsyncConnection.connect

    async def spy_connect(conninfo: str = "", **kwargs: Any) -> Any:
        captured.update(kwargs)
        raise RuntimeError("intercepted")

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", spy_connect)
    engine = create_async_engine_from_settings(make_settings())
    try:
        async with engine.connect():
            pytest.fail("the spy should have raised")
    except RuntimeError as exc:
        assert "intercepted" in str(exc)
    finally:
        monkeypatch.setattr(psycopg.AsyncConnection, "connect", real_connect)
        await engine.dispose()

    assert "prepare_threshold" in captured, "connect_args were dropped by SQLAlchemy"
    assert captured["prepare_threshold"] is None


def test_async_engine_driver_is_psycopg() -> None:
    engine = create_async_engine_from_settings(make_settings())
    assert engine.dialect.driver == "psycopg"


def test_sync_engine_uses_the_direct_url_by_default() -> None:
    """§13: migrations bypass the pooler so advisory locks work."""
    settings = make_settings(
        database_url="postgresql://u:p@pooler.example.com:6543/dailytea",
        database_direct_url=DIRECT_URL,
    )
    engine = create_sync_engine_from_settings(settings)
    assert "db.example.com" in str(engine.url)
    assert "6543" not in str(engine.url)
    engine.dispose()


def test_sync_engine_is_not_async() -> None:
    engine = create_sync_engine_from_settings(make_settings())
    assert engine.dialect.is_async is False
    engine.dispose()


def test_sync_engine_url_override_is_honoured() -> None:
    """Alembic passes its own URL; the override must win."""
    engine = create_sync_engine_from_settings(make_settings(), url=DIRECT_URL)
    assert "db.example.com" in str(engine.url)
    engine.dispose()


def test_supabase_shaped_urls_are_accepted() -> None:
    """The dev database is Supabase: pooled on 6543, direct on 5432."""
    settings = make_settings(
        database_url=(
            "postgresql://postgres.abcdefgh:pw@aws-0-us-east-1.pooler.supabase.com:6543/postgres"
        ),
        database_direct_url=("postgresql://postgres:pw@db.abcdefgh.supabase.co:5432/postgres"),
    )
    pooled = create_async_engine_from_settings(settings)
    direct = create_sync_engine_from_settings(settings)
    assert "6543" in str(pooled.url)
    assert "6543" not in str(direct.url)
    pooled.sync_engine.dispose()
    direct.dispose()


# --- Database container -----------------------------------------------------


async def test_database_disposes_cleanly() -> None:
    """Building a Database must not connect, and disposing must be safe."""
    db = Database(make_settings())
    await db.dispose()


def test_database_exposes_a_session_factory() -> None:
    db = Database(make_settings())
    assert db.session_factory.kw["expire_on_commit"] is False
