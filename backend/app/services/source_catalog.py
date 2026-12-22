"""Read the metadata-only suggestion catalog and follow one suggestion."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sources import config_hash, identity_config
from app.core.sources.settings import validate_config
from app.core.suggested_sources import CatalogEntry, load_suggested_sources
from app.repositories.errors import NotFoundError
from app.repositories.plugins import list_loaded
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import SourceRepository
from app.services.sources import FollowResult, add_configured

logger = logging.getLogger("app.services.source_catalog")


@dataclass(frozen=True)
class SuggestionView:
    id: str
    name: str
    description: str
    topic: str | None
    url: str
    plugin_id: str
    type_label: str
    added_to_paper: bool
    source_id: uuid.UUID | None


def _plugin_rows(plugins: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    return {str(row["id"]): row for row in plugins}


def _entry_digest(entry: CatalogEntry) -> str | None:
    try:
        return config_hash(identity_config(entry.plugin_id, entry.config))
    except ValueError:
        return None


def _entry_available(
    entry: CatalogEntry, plugins: dict[str, dict[str, object]]
) -> dict[str, object] | None:
    row = plugins.get(entry.plugin_id)
    if row is None or row.get("auth_provider"):
        return None
    schema = row.get("config_schema")
    if isinstance(schema, dict) and schema and validate_config(schema, entry.config):
        return None
    if _entry_digest(entry) is None:
        return None
    return row


async def list_suggestions(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID | None,
    suggested_file: Path | None,
) -> list[SuggestionView]:
    """Available suggestions in catalog order, with this paper's added state."""
    linked: dict[str, uuid.UUID] = {}
    if paper_id is not None:
        await ProfileRepository(session, user_id=user_id).get(paper_id)
        for item in await SourceRepository(session, user_id=user_id).list_for_profile(paper_id):
            try:
                digest = config_hash(identity_config(item.source.plugin_id, item.source.config))
            except ValueError:
                continue
            linked[digest] = item.source.id
    plugins = _plugin_rows(await list_loaded(session))
    views: list[SuggestionView] = []
    for entry in load_suggested_sources(suggested_file):
        row = _entry_available(entry, plugins)
        if row is None:
            logger.debug("suggestion unavailable: id=%s plugin=%s", entry.id, entry.plugin_id)
            continue
        digest = _entry_digest(entry)
        source_id = linked.get(digest) if digest is not None else None
        views.append(
            SuggestionView(
                id=entry.id,
                name=entry.name,
                description=entry.description,
                topic=entry.topic,
                url=entry.url,
                plugin_id=entry.plugin_id,
                type_label=str(row.get("name") or entry.plugin_id),
                added_to_paper=source_id is not None,
                source_id=source_id,
            )
        )
    return views


async def follow_suggestion(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    suggestion_id: str,
    paper_id: uuid.UUID | None,
    tags: list[str] | None,
    now: datetime,
    suggested_file: Path | None,
) -> tuple[FollowResult, str]:
    """Resolve a suggestion server-side and follow it through the normal add path."""
    entry = next(
        (one for one in load_suggested_sources(suggested_file) if one.id == suggestion_id),
        None,
    )
    if entry is None:
        raise NotFoundError("suggestion")
    plugins = _plugin_rows(await list_loaded(session))
    if _entry_available(entry, plugins) is None:
        raise NotFoundError("suggestion")
    result = await add_configured(
        session,
        user_id=user_id,
        now=now,
        plugin_id=entry.plugin_id,
        config=dict(entry.config),
        profile_id=paper_id,
        alias=entry.id,
        name=entry.name,
        tags=tags,
    )
    return result, entry.plugin_id
