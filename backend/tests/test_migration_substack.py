"""Migration 0015 moves Substack sources to the `substack` plugin (ADR-0043).

Runs the migration's own SQL against a real Postgres inside a transaction
that is rolled back, so the shared test database is left as it was.
"""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sources import config_hash, identity_config
from app.repositories.sources import SourceRepository
from tests.feeds import sign_up

pytestmark = pytest.mark.slow

MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "versions"
    / "20261030_0900_0015_substack_plugin.py"
)


def _migration():
    spec = importlib.util.spec_from_file_location("migration_0015", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def _source(
    session: AsyncSession, user_id: uuid.UUID, *, url: str, tags: list[str], plugin_id: str = "rss"
) -> uuid.UUID:
    config = {"url": url, "full_text": False}
    source_id, _ = await SourceRepository(session, user_id=user_id).create_or_unarchive(
        plugin_id=plugin_id,
        name=url,
        config=config,
        config_hash=config_hash(identity_config(plugin_id, config)),
        tags=tags,
    )
    return source_id


async def _row(session: AsyncSession, source_id: uuid.UUID) -> dict:
    row = await session.execute(
        text("SELECT plugin_id, config, config_hash FROM sources WHERE id = :id"),
        {"id": source_id},
    )
    return dict(row.mappings().one())


async def test_upgrade_moves_only_tagged_substack_sources_and_keeps_their_identity(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    migration = _migration()
    user_id = await sign_up(api, users)
    tagged = await _source(
        session, user_id, url="https://demo.substack.com/feed", tags=["substack"]
    )
    plain = await _source(session, user_id, url="https://blog.example/feed", tags=[])
    before = await _row(session, tagged)

    await session.execute(text(migration.UPGRADE_SQL))
    after = await _row(session, tagged)
    assert after["plugin_id"] == "substack"
    # Same feed, same settings, same identity: history stays with the source.
    assert (after["config"], after["config_hash"]) == (before["config"], before["config_hash"])
    assert (await _row(session, plain))["plugin_id"] == "rss"

    await session.execute(text(migration.DOWNGRADE_SQL))
    assert (await _row(session, tagged))["plugin_id"] == "rss"
    await session.rollback()


async def test_downgrade_leaves_a_source_that_would_collide(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    """A plain `rss` source for the same feed already covers it on the way back."""
    migration = _migration()
    user_id = await sign_up(api, users)
    url = "https://demo.substack.com/feed"
    moved = await _source(session, user_id, url=url, tags=["substack"], plugin_id="substack")
    await _source(session, user_id, url=url, tags=[])  # plain rss, same identity

    await session.execute(text(migration.DOWNGRADE_SQL))  # must not hit the unique index
    assert (await _row(session, moved))["plugin_id"] == "substack"
    await session.rollback()
