"""Small first-paper setup decisions shared by the onboarding entry points."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sources import config_hash, identity_config
from app.onboarding.catalog import STARTER_SOURCES, StarterSource
from app.onboarding.configured_defaults import CONFIGURED_DEFAULTS
from app.repositories.errors import NotFoundError
from app.repositories.sources import SourceRepository
from app.services.papers import list_paper_sources
from app.services.sources import _follow


def starter_catalog() -> tuple[StarterSource, ...]:
    """Return the immutable catalog entries used for the onboarding preview."""
    return STARTER_SOURCES + CONFIGURED_DEFAULTS


async def follow_configured_defaults(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> None:
    """Follow trusted, schema-tested defaults without requiring a running worker.

    These are repository data, not user-supplied configs. The catalog tests check
    them against the shipped plugin schemas; normal user creation still uses
    add_configured and its runtime validation.
    """
    entries = []
    for source in CONFIGURED_DEFAULTS:
        if source.config is None:
            raise ValueError(f"configured default {source.alias} has no config")
        digest = config_hash(identity_config(source.plugin_id, source.config))
        entries.append((source, digest))
    rows = await session.execute(
        text(
            "SELECT s.id, s.plugin_id, s.config_hash, s.archived_at,"
            " EXISTS (SELECT 1 FROM profile_sources ps WHERE ps.user_id = :user_id"
            " AND ps.profile_id = :profile_id AND ps.source_id = s.id) AS linked"
            " FROM sources s WHERE s.user_id = :user_id AND s.config_hash = ANY(:hashes)"
        ),
        {"user_id": user_id, "profile_id": profile_id, "hashes": [digest for _, digest in entries]},
    )
    existing = {(row["plugin_id"], row["config_hash"]): row for row in rows.mappings()}
    repository = SourceRepository(session, user_id=user_id)
    for source, digest in entries:
        row = existing.get((source.plugin_id, digest))
        if row is not None:
            if row["archived_at"] is None and not row["linked"]:
                await repository.link(
                    profile_id=profile_id, source_id=row["id"], alias=source.alias
                )
            continue
        if source.config is None:
            raise ValueError(f"configured default {source.alias} has no config")
        await _follow(
            session,
            user_id=user_id,
            profile_id=profile_id,
            plugin_id=source.plugin_id,
            config=source.config,
            name=source.name,
            alias=source.alias,
            tags=list(source.tags),
            feed_url=None,
        )


async def apply_initial_source_selection(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    shown: set[uuid.UUID],
    selected: set[uuid.UUID],
) -> None:
    """Unlink only displayed, unchecked sources from this paper in the caller's transaction."""
    current = await list_paper_sources(session, user_id=user_id, profile_id=profile_id)
    available = {entry.source.id for entry in current}
    if not selected <= shown or not shown <= available:
        raise NotFoundError("source")
    for source_id in shown - selected:
        await session.execute(
            text(
                "DELETE FROM profile_sources WHERE user_id = :user_id"
                " AND profile_id = :profile_id AND source_id = :source_id"
            ),
            {"user_id": user_id, "profile_id": profile_id, "source_id": source_id},
        )


async def select_first_composer(
    session: AsyncSession, user_id: uuid.UUID, profile_id: uuid.UUID, onboarded_at: object
) -> None:
    """Use curated for first-paper setup without changing existing readers."""
    if onboarded_at is None:
        await session.execute(
            text("UPDATE profiles SET composer = 'curated' WHERE id = :p AND user_id = :u"),
            {"p": profile_id, "u": user_id},
        )
