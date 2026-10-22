"""Following sources. Substack creators are RSS sources (docs/plugins.md §4)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.source_secrets import decrypt_secrets, encrypt_secrets
from app.core.sources import config_hash, identity_config
from app.core.sources.settings import apply_update, secret_status
from app.core.sources.substack import normalize_substack
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import Source, SourceRepository
from app.services.papers import get_or_create_default
from app.services.plugins import config_schema_for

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


@dataclass(frozen=True)
class SourceSettings:
    """A source's settings as the API shows them. Secrets appear only as
    "stored or not", never as values (docs/adr/0014)."""

    source: Source
    schema: dict[str, Any]
    secrets_set: dict[str, bool]


async def get_source_settings(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID, secrets_key: str
) -> SourceSettings:
    """The source, its plugin's config schema, and which secrets are stored."""
    sources = SourceRepository(session, user_id=user_id)
    source = await sources.get(source_id)  # 404 before anything else
    schema = await config_schema_for(session, source.plugin_id)
    stored = decrypt_secrets(await sources.get_secrets(source_id), key=secrets_key)
    return SourceSettings(source, schema, secret_status(schema, stored))


async def update_source_settings(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    config: dict[str, Any],
    secrets: dict[str, str | None],
    secrets_key: str,
) -> SourceSettings:
    """Validate and save a settings edit. Takes effect on the next fetch.

    Nothing already fetched is rewritten, and `config_hash` is never part of
    the write, so the source stays the same row (docs/adr/0013, 0014). The
    caller commits.
    """
    sources = SourceRepository(session, user_id=user_id)
    source = await sources.get(source_id)
    schema = await config_schema_for(session, source.plugin_id)
    stored = decrypt_secrets(await sources.get_secrets(source_id), key=secrets_key)
    new_config, new_secrets = apply_update(
        schema,
        stored_config=source.config,
        stored_secrets=stored,
        config=config,
        secrets=secrets,
    )
    updated = await sources.update_settings(
        source_id,
        config=new_config,
        secrets_encrypted=encrypt_secrets(new_secrets, key=secrets_key),
    )
    return SourceSettings(updated, schema, secret_status(schema, new_secrets))
