"""Per-source RSS extraction settings, against a real Postgres (docs/adr/0013).

Drives the real API, the real ingest service and the real RSS plugin. Only
the network is faked (`tests.feeds.FakeWeb`).

Marked `slow`: the `(user_id, plugin_id, config_hash)` dedup index and the
append-only `item_versions` invariant are Postgres behaviour
(docs/testing-and-deployment.md §1).
"""

from __future__ import annotations

import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.plugins.host import LoadedPlugin
from app.services.ingest import run_ingest
from tests.feeds import FakeWeb, feed, sign_up

pytestmark = pytest.mark.slow


async def _paper_with_source(api: httpx.AsyncClient, users: list[str], handle: str) -> dict:
    """A signed-in user following one Substack. Returns the added-source body."""
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": handle})
    assert r.status_code == 201, r.text
    return r.json()


async def _config_hash(session: AsyncSession, source_id: uuid.UUID) -> str:
    row = await session.execute(
        text("SELECT config_hash FROM sources WHERE id = :id"), {"id": source_id}
    )
    return row.scalar_one()


async def _config(session: AsyncSession, source_id: uuid.UUID) -> dict:
    row = await session.execute(
        text("SELECT config FROM sources WHERE id = :id"), {"id": source_id}
    )
    return row.scalar_one()


# --- Defaults and the read side ------------------------------------------------


async def test_a_new_source_reports_todays_defaults(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    added = await _paper_with_source(api, users, "demo")
    sources = (await api.get(f"/v1/profiles/{added['profile_id']}/sources")).json()
    assert (sources[0]["full_text"], sources[0]["include_images"]) == (True, True)


# --- Editing, and the identity it must not disturb -----------------------------


async def test_patch_updates_settings_without_changing_identity(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    added = await _paper_with_source(api, users, "demo")
    source_id = added["source_id"]
    before = await _config_hash(session, source_id)

    r = await api.patch(f"/v1/sources/{source_id}/extraction", json={"full_text": False})
    assert r.status_code == 200, r.text
    assert r.json() == {"id": source_id, "full_text": False, "include_images": True}

    after = await _config_hash(session, source_id)
    assert after == before  # editing a setting is never "a different source"
    assert (await _config(session, source_id))["url"] == added["feed_url"]


async def test_patch_is_a_partial_update(api: httpx.AsyncClient, users: list[str]) -> None:
    added = await _paper_with_source(api, users, "demo")
    source_id = added["source_id"]

    await api.patch(f"/v1/sources/{source_id}/extraction", json={"include_images": False})
    r = await api.patch(f"/v1/sources/{source_id}/extraction", json={"full_text": False})
    assert r.json() == {"id": source_id, "full_text": False, "include_images": False}


async def test_patch_rejects_unknown_fields(api: httpx.AsyncClient, users: list[str]) -> None:
    added = await _paper_with_source(api, users, "demo")
    r = await api.patch(f"/v1/sources/{added['source_id']}/extraction", json={"full_txt": False})
    assert r.status_code == 422


# --- Scoping: 404, never 403 ---------------------------------------------------


async def test_patch_on_another_users_source_is_404(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    added = await _paper_with_source(api, users, "demo")
    api.cookies.clear()
    await sign_up(api, users)
    r = await api.patch(f"/v1/sources/{added['source_id']}/extraction", json={"full_text": False})
    assert r.status_code == 404


async def test_patch_on_a_nonexistent_source_is_404(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    r = await api.patch(f"/v1/sources/{uuid.uuid4()}/extraction", json={"full_text": False})
    assert r.status_code == 404


async def test_patch_requires_a_session(api: httpx.AsyncClient, users: list[str]) -> None:
    added = await _paper_with_source(api, users, "demo")
    api.cookies.clear()
    r = await api.patch(f"/v1/sources/{added['source_id']}/extraction", json={"full_text": False})
    assert r.status_code == 401


# --- End to end: the setting takes effect on the next fetch, never rewrites history --


async def test_changed_setting_affects_only_the_next_fetch(
    api: httpx.AsyncClient,
    database: Database,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    added = await _paper_with_source(api, users, "demo")
    source_id = added["source_id"]
    user_id = (
        await session.execute(text("SELECT user_id FROM sources WHERE id = :id"), {"id": source_id})
    ).scalar_one()

    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    async with web.client() as http:
        await run_ingest(session, user_id=user_id, source_id=source_id, plugins=plugins, http=http)
    await session.commit()

    before = (
        (
            await session.execute(
                text("SELECT id, payload FROM item_versions WHERE user_id = :u"), {"u": user_id}
            )
        )
        .mappings()
        .one()
    )
    assert "body" in before["payload"]

    r = await api.patch(f"/v1/sources/{source_id}/extraction", json={"full_text": False})
    assert r.status_code == 200

    web.bodies["demo.substack.com"] = feed(("one", "First post"), ("two", "Second post"))
    async with web.client() as http:
        result = await run_ingest(
            session, user_id=user_id, source_id=source_id, plugins=plugins, http=http
        )
    await session.commit()
    # "First post"'s own content hasn't changed, but the setting changed what
    # gets *extracted* from it, which is a different payload and so a new
    # version — both re-fetched items get one, not just the brand-new one.
    assert (result.items_seen, result.items_new) == (2, 2)

    # The already-stored version is untouched: immutability holds.
    after = (
        (
            await session.execute(
                text("SELECT id, payload FROM item_versions WHERE id = :id"), {"id": before["id"]}
            )
        )
        .mappings()
        .one()
    )
    assert after == before

    new_versions = (
        (
            await session.execute(
                text(
                    "SELECT title, payload FROM item_versions"
                    " WHERE user_id = :u AND id != :id ORDER BY title"
                ),
                {"u": user_id, "id": before["id"]},
            )
        )
        .mappings()
        .all()
    )
    assert [row["title"] for row in new_versions] == ["First post", "Second post"]
    for row in new_versions:  # the new setting applied to both of this fetch's versions
        assert "body" not in row["payload"]
