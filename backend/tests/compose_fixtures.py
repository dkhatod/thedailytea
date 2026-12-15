"""Seed helpers for compose tests (TASK-DK0003).

Builds a paper (profile), its linked sources, and pool items (items +
item_versions) through raw SQL, the same way `tests/support.py` seeds users.
The session fixture rolls everything back at teardown; callers that commit
(services, API) must delete what they created, tracked through `cleanup`.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

LAYOUT: dict[str, Any] = {
    "schema": 1,
    "name": "Test layout",
    "sections": [
        {
            "key": "lead",
            "title": "Top story",
            "span": 8,
            "style": "lead",
            "feed": {"aliases": ["alpha"]},
            "window": "24h",
            "rank": "newest_first",
            "cap": 1,
        },
        {
            "key": "more",
            "title": "More",
            "span": 12,
            "style": "list",
            "feed": {"aliases": ["alpha", "beta"]},
            "window": "24h",
            "rank": "newest_first",
        },
    ],
}

SCHEDULE = {
    "schema": 1,
    "days": [1, 2, 3, 4, 5],
    "time": "07:00",
    "timezone": "America/New_York",
}


def _content_hash(body: str) -> bytes:
    return hashlib.sha256(body.encode()).digest()


async def seed_profile(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    layout: dict | None = None,
    schedule: dict | None = None,
    next_compose_at: datetime | None = None,
    # Pinned, not inherited: legacy-path coverage (compose service, preview)
    # must not silently follow the DB server_default, which step 1b flips to
    # curated. Curated-intent callers pass composer="curated" explicitly.
    composer: str = "legacy",
) -> uuid.UUID:
    row = await session.execute(
        text(
            "INSERT INTO profiles (user_id, name, schedule, layout, next_compose_at, composer)"
            " VALUES (:u, 'Test paper', CAST(:s AS jsonb), CAST(:l AS jsonb), :n, :c)"
            " RETURNING id"
        ),
        {
            "u": user_id,
            "s": _json(schedule or SCHEDULE),
            "l": _json(layout or LAYOUT),
            "n": next_compose_at,
            "c": composer,
        },
    )
    await session.flush()
    return row.scalar_one()


async def seed_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    alias: str,
    enabled: bool = True,
    tags: Sequence[str] = (),
) -> uuid.UUID:
    config_hash = f"{alias}-{uuid.uuid4().hex}"
    row = await session.execute(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config, enabled, config_hash, tags)"
            " VALUES (:u, 'test', :name, '{}'::jsonb, :e, :h, :tags) RETURNING id"
        ),
        {"u": user_id, "name": alias, "e": enabled, "h": config_hash, "tags": list(tags)},
    )
    await session.flush()
    return row.scalar_one()


async def link_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    source_id: uuid.UUID,
    alias: str,
    priority: int = 3,
    muted: bool = False,
) -> None:
    await session.execute(
        text(
            "INSERT INTO profile_sources (profile_id, source_id, alias, priority, muted, user_id)"
            " VALUES (:p, :s, :a, :pr, :m, :u)"
        ),
        {"p": profile_id, "s": source_id, "a": alias, "pr": priority, "m": muted, "u": user_id},
    )
    await session.flush()


async def seed_item(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    external_id: str,
    title: str,
    url: str | None,
    canonical_url: str | None = None,
    published_at: datetime | None,
    item_type: str = "article",
    payload: dict[str, object] | None = None,
    created_at: datetime | None = None,
) -> tuple[uuid.UUID, uuid.UUID]:
    """One item with one version. Returns (item_id, item_version_id).

    `created_at` is the item's `first_seen_at` (the article clock's fallback);
    None keeps the column default.
    """
    item = await session.execute(
        text(
            "INSERT INTO items (source_id, external_id, user_id, created_at)"
            " VALUES (:s, :e, :u, COALESCE(:seen, now())) RETURNING id"
        ),
        {"s": source_id, "e": external_id, "u": user_id, "seen": created_at},
    )
    item_id = item.scalar_one()
    version = await session.execute(
        text(
            "INSERT INTO item_versions"
            " (item_id, type, schema_version, title, url, canonical_url, canonical_url_version,"
            "  published_at, payload, content_hash, content_hash_version, user_id, revision)"
            " VALUES (:i, :t, 1, :title, :url, :c, :cv, :p, CAST(:payload AS jsonb),"
            "  CAST(:h AS bytea), 1, :u, 1) RETURNING id"
        ),
        {
            "i": item_id,
            "t": item_type,
            "title": title,
            "url": url,
            "c": canonical_url if canonical_url is not None else url,
            # `item_versions_canonical_version_pairing`: the version is NULL
            # exactly when the URL is, so a null-URL item (a `status_event`)
            # seeds without inventing a canonical form.
            "cv": 1 if (canonical_url if canonical_url is not None else url) is not None else None,
            "p": published_at,
            "payload": json.dumps(payload or {}),
            "h": _content_hash(title),
            "u": user_id,
        },
    )
    await session.flush()
    return item_id, version.scalar_one()


def _json(value: object) -> str:
    return json.dumps(value)
