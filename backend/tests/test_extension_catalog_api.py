"""GET /v1/extensions: one package catalog for sources and looks.

Marked `slow`: needs `TEST_DATABASE_URL` because the source packages come
from the loaded plugin catalog the worker writes.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.tokens import new_session_token
from app.db import Database
from app.platform.errors import REGISTRY
from app.plugins.host import LoadedPlugin
from app.services.plugins import record_loaded_plugins
from tests.fixtures_app import app_client
from tests.support import make_user, sweep_users

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
_CREATED: list[uuid.UUID] = []


@pytest.fixture()
async def client(
    database: Database, session: AsyncSession, plugins: dict[str, LoadedPlugin]
) -> AsyncIterator[httpx.AsyncClient]:
    await record_loaded_plugins(session, (p.manifest for p in plugins.values()))
    await session.commit()
    async with app_client(database) as c:
        yield c
    await session.execute(text("DELETE FROM plugins"))
    await session.rollback()
    await sweep_users(session, _CREATED)
    _CREATED.clear()
    await session.commit()


async def _auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = new_session_token()
    _CREATED.append(user_id)
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


async def test_the_extensions_catalog_lists_source_and_style_packages(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _auth(client, session, await make_user(session))
    body = await client.get("/v1/extensions")
    assert body.status_code == 200, body.text
    rows = {row["id"]: row for row in body.json()}
    assert {"rss", "magazine"} <= set(rows)
    source = rows["rss"]["capabilities"][0]
    assert source["kind"] == "source"
    assert source["contract"] == "source-plugin@1"
    assert "network" in source["permissions"]
    assert source["trust_tier"] == "operator_code"
    assert source["install_policy"] == "operator_only"
    style = rows["magazine"]["capabilities"][0]
    assert style["kind"] == "style"
    assert style["contract"] == "style-pack@1"
    assert style["permissions"] == ["layout"]
    assert style["trust_tier"] == "data_only"
    assert style["install_policy"] == "user_safe"


async def test_a_corrupt_plugin_row_fails_closed_typed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _auth(client, session, await make_user(session))
    await session.execute(
        text(
            "INSERT INTO plugins (id, version, manifest, loaded)"
            " VALUES (:id, :version, CAST(:manifest AS jsonb), true)"
        ),
        {"id": "", "version": "0", "manifest": "{}"},
    )
    await session.commit()
    try:
        response = await client.get("/v1/extensions")
        assert response.status_code == 422, response.text
        assert response.headers["content-type"].startswith("application/problem+json")
        body = response.json()
        assert body["code"] == "invalid_capability"
        assert body["category"] == "validation"
        assert body["retryable"] is False
        assert body["detail"] == REGISTRY.spec_for("invalid_capability").detail
        assert "not a non-empty string" not in response.text
    finally:
        await session.execute(text("DELETE FROM plugins WHERE id = ''"))
        await session.commit()


async def test_the_extensions_catalog_marks_the_users_paper_usage(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _auth(client, session, await make_user(session))
    paper = await client.get("/v1/profiles/default")
    assert paper.status_code == 200, paper.text
    body = await client.get("/v1/extensions")
    assert body.status_code == 200, body.text
    rows = {row["id"]: row for row in body.json()}
    style = rows["magazine"]["capabilities"][0]
    assert style["used_by"] == [paper.json()["name"]]
    assert rows["rss"]["capabilities"][0]["used_by"] == []
