"""Small first-paper setup decisions shared by the onboarding entry points."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sources import config_hash, identity_config
from app.onboarding.configured_defaults import CONFIGURED_DEFAULTS
from app.repositories.errors import NotFoundError
from app.repositories.library import LibraryRepository
from app.repositories.sources import SourceRepository
from app.services.onboarding_starter_catalog import starter_catalog as starter_catalog
from app.services.papers import list_paper_sources
from app.services.plugin_schema import require_plugin_config_schema
from app.services.source_sections import default_section
from app.services.sources import _follow


async def follow_configured_defaults(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID, now: datetime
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
        schema = await require_plugin_config_schema(session, source.plugin_id)
        digest = config_hash(identity_config(source.plugin_id, schema, source.config))
        entries.append((source, digest, source.config, schema))
    rows = await session.execute(
        text(
            "SELECT s.id, s.plugin_id, s.config_hash, s.removed_at AS archived_at,"
            " EXISTS (SELECT 1 FROM paper_sources ps WHERE ps.user_id = :user_id"
            " AND ps.paper_id = :profile_id AND ps.source_id = s.id) AS linked"
            " FROM sources s WHERE s.user_id = :user_id AND s.config_hash = ANY(:hashes)"
        ),
        {"user_id": user_id, "profile_id": profile_id, "hashes": [entry[1] for entry in entries]},
    )
    existing = {(row["plugin_id"], row["config_hash"]): row for row in rows.mappings()}
    repository = SourceRepository(session, user_id=user_id)
    for source, digest, config, schema in entries:
        row = existing.get((source.plugin_id, digest))
        if row is not None:
            if row["archived_at"] is None and not row["linked"]:
                _, added = await repository.link(
                    profile_id=profile_id, source_id=row["id"], alias=source.alias
                )
                if added:
                    choice = default_section(
                        plugin_id=source.plugin_id,
                        tags=source.tags,
                        genre=source.genre,
                        config=source.config,
                    )
                    await repository.set_initial_home(
                        profile_id=profile_id, source_id=row["id"], section=choice.section
                    )
            continue
        await _follow(
            session,
            user_id=user_id,
            now=now,
            profile_id=profile_id,
            plugin_id=source.plugin_id,
            schema=schema,
            config=config,
            name=source.name,
            alias=source.alias,
            tags=list(source.tags),
            feed_url=None,
            genre=source.genre,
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
    await LibraryRepository(session, user_id=user_id).remove_links(
        profile_id=profile_id, source_ids=sorted(shown - selected)
    )
