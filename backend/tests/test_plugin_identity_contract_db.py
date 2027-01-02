"""An operator plugin's identity comes from its own config schema.

The fixture plugin `board_demo` declares two readOnly identity fields and one
setting. It is loaded like any operator plugin from PLUGINS_DIR and creates,
follows and edits sources with no change to core files. Marked slow: needs
TEST_DATABASE_URL.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.plugins.host import LoadedPlugin, PluginHost
from app.services.plugin_quality import record_loaded_plugins
from tests.feeds import REPO_ROOT, FakeWeb, sign_up
from tests.source_plugin_support import _listed, _post_with_worker
from thedailytea_sdk.sdk import PluginManifest

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("pin_press_clock")]

FIXTURE_PLUGINS = Path(__file__).parent / "fixtures" / "plugins"


@pytest.fixture(scope="module")
def all_plugins() -> dict[str, LoadedPlugin]:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins", FIXTURE_PLUGINS).discover()
    assert not skipped, skipped
    return {p.manifest.id: p for p in loaded}


@pytest.fixture()
async def catalog(session: AsyncSession, all_plugins: dict[str, LoadedPlugin]) -> None:
    await record_loaded_plugins(session, (p.manifest for p in all_plugins.values()))
    await session.commit()


@pytest.fixture()
def worker_alive(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _alive(*_args: object, **_kwargs: object) -> bool:
        return True

    monkeypatch.setattr("app.services.sources.worker_is_alive", _alive)


def _no_render() -> Any:
    async def render(url: str, **_: object) -> Any:
        raise AssertionError(f"unexpected render: {url}")

    return SimpleNamespace(render=render)


async def _config_hash(session: AsyncSession, source_id: str) -> str:
    row = await session.execute(
        text("SELECT config_hash FROM sources WHERE id = :id"), {"id": UUID(source_id)}
    )
    return row.scalar_one()


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_an_operator_plugin_creates_and_follows_its_source_from_schema_alone(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    all_plugins: dict[str, LoadedPlugin],
    users: list[str],
    session: AsyncSession,
) -> None:
    await sign_up(api, users)
    first = await _post_with_worker(
        api,
        database,
        web,
        all_plugins,
        _no_render(),
        {
            "plugin_id": "board_demo",
            "config": {"tenant": "acme", "board": "reading"},
            "name": "Reading",
        },
    )
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["checked"] is True
    assert body["feed_url"] is None
    assert body["created"] is True
    listed = await _listed(api)
    assert [
        (s["name"], s["plugin_id"], s["health"], s["last_run_items"], s["tags"]) for s in listed
    ] == [("Reading", "board_demo", "ok", 1, ["board_demo", "article"])]

    same = await _post_with_worker(
        api,
        database,
        web,
        all_plugins,
        _no_render(),
        {
            "plugin_id": "board_demo",
            "config": {"tenant": "acme", "board": "reading", "limit": 5},
            "name": "Reading",
        },
    )
    assert same.status_code == 201, same.text
    assert same.json()["source_id"] == body["source_id"]
    assert same.json()["created"] is False
    assert same.json()["already_following"] is True

    other = await _post_with_worker(
        api,
        database,
        web,
        all_plugins,
        _no_render(),
        {
            "plugin_id": "board_demo",
            "config": {"tenant": "acme", "board": "watchlist"},
            "name": "Watchlist",
        },
    )
    assert other.status_code == 201, other.text
    assert other.json()["source_id"] != body["source_id"]
    assert {s["name"] for s in await _listed(api)} == {"Reading", "Watchlist"}

    before = await _config_hash(session, body["source_id"])
    edited = await api.put(
        f"/v1/sources/{body['source_id']}/settings", json={"config": {"limit": 7}}
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["config"] == {"tenant": "acme", "board": "reading", "limit": 7}
    assert await _config_hash(session, body["source_id"]) == before


@pytest.mark.usefixtures("worker_alive", "catalog")
async def test_a_config_missing_an_identity_key_is_a_typed_invalid_config(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    r = await api.post(
        "/v1/sources/plugin",
        json={
            "plugin_id": "board_demo",
            "config": {"tenant": "acme"},
            "name": "No board",
            "verify": False,
        },
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "invalid_config"
    assert r.json()["errors"] == [
        {"field": "board", "code": "required", "pointer": "/config/board"}
    ]
    assert await _listed(api) == []


@pytest.mark.usefixtures("catalog")
async def test_a_catalog_schema_without_an_identity_declaration_is_a_typed_422(
    api: httpx.AsyncClient, users: list[str], session: AsyncSession
) -> None:
    await sign_up(api, users)
    bad = PluginManifest(
        id="no_identity_demo",
        name="No identity (tests only)",
        version="1.0.0",
        sdk=">=1.0,<2.0",
        produces=("article@1",),
        config_schema={
            "type": "object",
            "required": ["handle"],
            "properties": {"handle": {"type": "string"}},
        },
    )
    await record_loaded_plugins(session, (bad,))
    await session.commit()
    r = await api.post(
        "/v1/sources/plugin",
        json={
            "plugin_id": "no_identity_demo",
            "config": {"handle": "x"},
            "name": "X",
            "verify": False,
        },
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "plugin_identity_missing"
    assert r.json()["errors"] == [
        {"field": "no_identity_demo", "code": "identity_missing", "pointer": None}
    ]
    assert await _listed(api) == []
