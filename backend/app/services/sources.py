"""Following sources. Substack creators are RSS sources (docs/plugins.md §4)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sources import config_hash, identity_config
from app.core.sources.extraction import extraction_patch
from app.core.sources.substack import normalize_substack
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import Source, SourceRepository
from app.services.papers import get_or_create_default

RSS_PLUGIN = "rss"
SUBSTACK_TAG = "substack"


@dataclass(frozen=True)
class FollowResult:
    source_id: uuid.UUID
    profile_id: uuid.UUID
    alias: str
    name: str
    feed_url: str
    created: bool


async def add_substack(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    handle_or_url: str,
    profile_id: uuid.UUID | None = None,
    alias: str | None = None,
    name: str | None = None,
) -> FollowResult:
    """Follow a Substack in a paper (the default paper when none is given).

    Following the same publication twice reuses the source row (total unique
    index on config hash). Nothing is fetched here — the API never fetches;
    posts arrive when the paper is next generated (`app.services.refresh`).
    The caller commits.
    """
    substack = normalize_substack(handle_or_url)
    if profile_id is None:
        profile_id = (await get_or_create_default(session, user_id=user_id)).id
    else:
        await ProfileRepository(session, user_id=user_id).get(profile_id)  # 404 if not theirs

    config = {"url": substack.feed_url}
    sources = SourceRepository(session, user_id=user_id)
    source_id, created = await sources.create_or_unarchive(
        plugin_id=RSS_PLUGIN,
        name=name or substack.name,
        config=config,
        config_hash=config_hash(identity_config(config)),
        tags=[SUBSTACK_TAG],
    )
    linked_alias = await sources.link(
        profile_id=profile_id, source_id=source_id, alias=alias or substack.alias
    )
    display_name = name or substack.name
    return FollowResult(
        source_id=source_id,
        profile_id=profile_id,
        alias=linked_alias,
        name=display_name,
        feed_url=substack.feed_url,
        created=created,
    )


def extraction_fields(source: Source) -> tuple[bool, bool]:
    """A source's current extraction settings, defaulted (docs/adr/0013)."""
    return (
        bool(source.config.get("full_text", True)),
        bool(source.config.get("include_images", True)),
    )


async def update_source_extraction(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    full_text: bool | None,
    include_images: bool | None,
) -> Source:
    """Edit an RSS source's extraction settings. Never touches its identity.

    `full_text`/`include_images` only change what the *next* fetch of this
    source extracts (docs/adr/0013) — nothing already stored is rewritten,
    and `config_hash` (the `(user_id, plugin_id, config_hash)` dedup key) is
    never part of this write, so the source stays the same row. 404 (via the
    repository) when the source is not the caller's, or is not `rss`.
    """
    patch = extraction_patch(full_text=full_text, include_images=include_images)
    return await SourceRepository(session, user_id=user_id).update_config(
        source_id, plugin_id=RSS_PLUGIN, patch=patch
    )
