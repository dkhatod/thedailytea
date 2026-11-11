"""`GET /v1/sources/tag-dry-run` (ADR-0052).

Read-only and user-scoped: it reports the tag edits a default-tag change would
make, names each selector it would alter, and writes nothing. Another user's
sources never appear.
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.feeds import sign_up

pytestmark = pytest.mark.slow


async def _user_id(session: AsyncSession) -> str:
    return str(await session.scalar(text("SELECT id FROM users ORDER BY created_at DESC LIMIT 1")))


async def test_the_dry_run_reports_a_selector_it_would_change(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    await sign_up(api, users)
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    user = await _user_id(session)
    # A source carrying the reader's own word `video`, and a section that
    # selects by it. `video` is a kind word now, so the edit changes the match.
    source_id = await session.scalar(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config, enabled, config_hash, tags)"
            " VALUES (:u, 'test', 'Mixed', '{}'::jsonb, true, 'dry-run-1', :tags) RETURNING id"
        ),
        {"u": user, "tags": ["video"]},
    )
    await session.execute(
        text(
            "INSERT INTO profile_sources (user_id, profile_id, source_id, alias, priority)"
            " VALUES (:u, :p, :s, 'mixed', 3)"
        ),
        {"u": user, "p": paper, "s": source_id},
    )
    await session.execute(
        text("UPDATE profiles SET layout = CAST(:l AS jsonb) WHERE id = :p"),
        {
            "p": paper,
            "l": __import__("json").dumps(
                {
                    "schema": 1,
                    "name": "Tag dry run",
                    "sections": [{"key": "front", "title": "Front", "feed": {"tags": ["video"]}}],
                }
            ),
        },
    )
    await session.commit()

    r = await api.get("/v1/sources/tag-dry-run")

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["any_change"] is True
    (change,) = [one for one in body["changes"] if one["alias"] == "mixed"]
    assert change["converted"] == ["video"]
    assert change["before"] == ["video"]
    # A converted label keeps the reader's word, so the old section still exists.
    assert change["after"] == ["video-label"]
