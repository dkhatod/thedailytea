"""A source's settings: read, edit, and remove (docs/plugins.md)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.source_secrets import decrypt_secrets, encrypt_secrets
from app.core.sources.settings import apply_update, secret_status
from app.repositories.sources import Source, SourceRepository
from app.services.plugin_quality import SourceQuality, source_quality
from app.services.plugins import SettingsUnavailableError


@dataclass(frozen=True)
class SourceSettings:
    """A source's settings as the API shows them. Secrets appear only as
    "stored or not", never as values (docs/plugins.md)."""

    source: Source
    schema: dict[str, Any]
    secrets_set: dict[str, bool]
    quality: SourceQuality


async def get_source_settings(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID, secrets_key: str
) -> SourceSettings:
    """The source, its plugin's config schema, and which secrets are stored.

    One round-trip: the row, its health, its encrypted secrets and the
    plugin's schema come back joined (TASK-DK0064), because the cloud
    round-trip — not the SQL — is the cost of opening the card.
    """
    bundle = await SourceRepository(session, user_id=user_id).get_settings_bundle(source_id)
    if bundle.config_schema is None:
        raise SettingsUnavailableError()
    stored = decrypt_secrets(bundle.secrets_encrypted, key=secrets_key)
    status = secret_status(bundle.config_schema, stored)
    manifest = (
        bundle.plugin_manifest
        if isinstance(bundle.plugin_manifest, Mapping)
        else {"id": bundle.source.plugin_id, "config_schema": bundle.config_schema}
    )
    return SourceSettings(bundle.source, bundle.config_schema, status, source_quality(manifest))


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
    the write, so the source stays the same row (docs/plugins.md). The
    caller commits.
    """
    sources = SourceRepository(session, user_id=user_id)
    bundle = await sources.get_settings_bundle(source_id)
    if bundle.config_schema is None:
        raise SettingsUnavailableError()
    stored = decrypt_secrets(bundle.secrets_encrypted, key=secrets_key)
    new_config, new_secrets = apply_update(
        bundle.config_schema,
        stored_config=bundle.source.config,
        stored_secrets=stored,
        config=config,
        secrets=secrets,
    )
    updated = await sources.update_settings(
        source_id,
        config=new_config,
        secrets_encrypted=encrypt_secrets(new_secrets, key=secrets_key),
    )
    status = secret_status(bundle.config_schema, new_secrets)
    manifest = (
        bundle.plugin_manifest
        if isinstance(bundle.plugin_manifest, Mapping)
        else {"id": updated.plugin_id, "config_schema": bundle.config_schema}
    )
    return SourceSettings(updated, bundle.config_schema, status, source_quality(manifest))


async def remove_source(session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID) -> None:
    """Remove a source from the user's papers. Past editions are not changed.

    A soft delete: the next edition skips it, editions already made keep their
    items. The caller commits.
    """
    await SourceRepository(session, user_id=user_id).archive(source_id)
