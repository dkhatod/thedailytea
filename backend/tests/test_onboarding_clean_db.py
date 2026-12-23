"""Clean-v1 onboarding, paper ensure and metadata-only suggestions on real Postgres."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import LoadedPlugin
from app.services.plugins import record_loaded_plugins
from tests.feeds import sign_up
from tests.fixtures_app import app_client
from tests.source_add import add_source

pytestmark = pytest.mark.slow


async def _seed_plugins(session: AsyncSession, plugins: dict[str, LoadedPlugin]) -> None:
    await record_loaded_plugins(session, (plugin.manifest for plugin in plugins.values()))
    await session.commit()


async def _count(session: AsyncSession, sql: str, params: dict[str, Any]) -> int:
    value = await session.scalar(text(sql), params)
    return int(value or 0)


async def test_put_onboarding_paper_is_explicit_idempotent_and_links_no_sources(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str]
) -> None:
    user_id = await sign_up(api, users)
    old_get = await api.get("/v1/onboarding/paper")
    assert old_get.status_code == 405, old_get.text
    old_catalog = await api.get("/v1/onboarding/catalog")
    assert old_catalog.status_code == 404, old_catalog.text
    assert old_catalog.json()["code"] == "not_found"

    first = await api.put("/v1/onboarding/paper")
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["name"]
    again = await api.put("/v1/onboarding/paper")
    assert again.status_code == 200, again.text
    assert again.json() == first_body

    paper = first_body["profile_id"]
    assert (
        await _count(session, "SELECT count(*) FROM papers WHERE user_id = :u", {"u": user_id}) == 1
    )
    assert (
        await _count(session, "SELECT count(*) FROM sources WHERE user_id = :u", {"u": user_id})
        == 0
    )
    assert (
        await _count(
            session, "SELECT count(*) FROM paper_sources WHERE user_id = :u", {"u": user_id}
        )
        == 0
    )
    jobs = await _count(session, "SELECT count(*) FROM jobs WHERE user_id = :u", {"u": user_id})
    assert jobs == 0
    onboarded = await session.scalar(
        text("SELECT onboarded_at FROM users WHERE id = :u"), {"u": user_id}
    )
    assert onboarded is None
    assert (await api.put("/v1/onboarding/paper")).json()["profile_id"] == paper


async def test_source_catalog_is_metadata_only_and_reports_added_state(
    api: httpx.AsyncClient,
    session: AsyncSession,
    users: list[str],
    plugins: dict[str, LoadedPlugin],
) -> None:
    await _seed_plugins(session, plugins)
    user_id = await sign_up(api, users)
    paper = (await api.put("/v1/onboarding/paper")).json()["profile_id"]
    catalog = await api.get(f"/v1/source-catalog?paper_id={paper}")
    assert catalog.status_code == 200, catalog.text
    items = catalog.json()["items"]
    assert len(items) >= 6
    assert {item["plugin_id"] for item in items} >= {"substack", "rss", "youtube"}
    for item in items:
        assert {"id", "name", "description", "url", "plugin_id"} <= set(item)
        assert "config" not in item and "feed_url" not in item
        assert item["description"]
        assert item["added_to_paper"] is False and item["source_id"] is None
    chosen = next(item for item in items if item["plugin_id"] == "substack")

    added = await api.post(
        f"/v1/source-catalog/{chosen['id']}/add",
        json={"profile_id": paper, "verify": False},
    )
    assert added.status_code == 201, added.text
    source_id = added.json()["source_id"]
    assert added.json()["profile_id"] == paper
    assert (
        await _count(session, "SELECT count(*) FROM sources WHERE user_id = :u", {"u": user_id})
        == 1
    )
    assert (
        await _count(
            session,
            "SELECT count(*) FROM paper_sources WHERE user_id = :u AND paper_id = :p",
            {"u": user_id, "p": paper},
        )
        == 1
    )
    marked = (await api.get(f"/v1/source-catalog?paper_id={paper}")).json()["items"]
    by_id = {item["id"]: item for item in marked}
    assert by_id[chosen["id"]]["added_to_paper"] is True
    assert by_id[chosen["id"]]["source_id"] == source_id
    assert sum(item["added_to_paper"] for item in marked) == 1

    duplicate = await api.post(
        f"/v1/source-catalog/{chosen['id']}/add",
        json={"profile_id": paper, "verify": False},
    )
    assert duplicate.status_code == 201, duplicate.text
    assert duplicate.json()["already_following"] is True
    assert duplicate.json()["source_id"] == source_id
    assert (
        await _count(session, "SELECT count(*) FROM sources WHERE user_id = :u", {"u": user_id})
        == 1
    )

    missing = await api.post("/v1/source-catalog/no-such-entry/add", json={"profile_id": paper})
    assert missing.status_code == 404, missing.text
    assert missing.json()["code"] == "not_found"
    assert missing.json()["request_id"] == missing.headers["x-request-id"]

    await api.post("/v1/logout")
    await sign_up(api, users)
    foreign_catalog = await api.get(f"/v1/source-catalog?paper_id={paper}")
    assert foreign_catalog.status_code == 404, foreign_catalog.text
    assert foreign_catalog.json()["code"] == "not_found"
    foreign_add = await api.post(
        f"/v1/source-catalog/{chosen['id']}/add",
        json={"profile_id": paper, "verify": False},
    )
    assert foreign_add.status_code == 404, foreign_add.text
    assert foreign_add.json()["code"] == "not_found"


async def test_first_edition_needs_a_linked_source_and_uses_only_selected_ones(
    api: httpx.AsyncClient,
    session: AsyncSession,
    users: list[str],
    plugins: dict[str, LoadedPlugin],
) -> None:
    await _seed_plugins(session, plugins)
    user_id = await sign_up(api, users)
    paper = (await api.put("/v1/onboarding/paper")).json()["profile_id"]

    refused = await api.post("/v1/onboarding", json={})
    assert refused.status_code == 422, refused.text
    body = refused.json()
    assert body["code"] == "onboarding_sources_required"
    assert body["category"] == "validation" and body["retryable"] is False
    assert body["request_id"] == refused.headers["x-request-id"]
    jobs = await _count(session, "SELECT count(*) FROM jobs WHERE user_id = :u", {"u": user_id})
    assert jobs == 0
    assert (
        await session.scalar(text("SELECT onboarded_at FROM users WHERE id = :u"), {"u": user_id})
        is None
    )

    old_payloads = (
        {"skip_setup": True},
        {"skip_setup": True, "selection": {"shown": [], "selected": []}},
    )
    for old in old_payloads:
        rejected = await api.post("/v1/onboarding", json=old)
        assert rejected.status_code == 422, rejected.text
        assert rejected.json()["code"] == "validation_error"

    items = (await api.get(f"/v1/source-catalog?paper_id={paper}")).json()["items"]
    suggestion = next(item for item in items if item["plugin_id"] == "substack")
    assert (
        await api.post(
            f"/v1/source-catalog/{suggestion['id']}/add",
            json={"profile_id": paper, "verify": False},
        )
    ).status_code == 201
    assert (
        await add_source(
            api, "feed", url="https://hnrss.org/frontpage", profile_id=paper, verify=False
        )
    ).status_code == 201

    created = await api.post("/v1/onboarding", json={})
    assert created.status_code == 202, created.text
    result = created.json()
    assert result["profile_id"] == paper
    assert isinstance(result["job_id"], int)
    job = (
        (
            await session.execute(
                text("SELECT kind, state, user_id, payload FROM jobs WHERE id = :id"),
                {"id": result["job_id"]},
            )
        )
        .mappings()
        .one()
    )
    assert (job["kind"], job["state"], job["user_id"]) == ("compose", "pending", user_id)
    assert job["payload"]["first_edition"] is True
    linked = await session.scalar(
        text(
            "SELECT count(*) FROM paper_sources ps JOIN sources s ON s.id = ps.source_id"
            " WHERE ps.user_id = :u AND ps.paper_id = :p"
        ),
        {"u": user_id, "p": paper},
    )
    assert linked == 2
    assert (
        await _count(session, "SELECT count(*) FROM sources WHERE user_id = :u", {"u": user_id})
        == 2
    )
    assert (
        await session.scalar(
            text("SELECT onboarded_at IS NOT NULL FROM users WHERE id = :u"), {"u": user_id}
        )
        is True
    )

    retry = await api.post("/v1/onboarding", json={})
    assert retry.status_code == 200, retry.text
    assert retry.json() == result


async def test_instance_suggestions_file_replaces_bundled_catalog(
    database: Any,
    session: AsyncSession,
    users: list[str],
    plugins: dict[str, LoadedPlugin],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _seed_plugins(session, plugins)
    path = tmp_path / "operator.toml"
    path.write_text(
        '[[suggestions]]\nid = "operator-pick"\nname = "Operator Pick"\n'
        'description = "One operator-configured suggestion."\ntopic = "News"\n'
        'url = "https://operator.example"\nplugin_id = "rss"\n'
        '[suggestions.config]\nurl = "https://operator.example/feed"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("TDT_SUGGESTED_SOURCES_FILE", str(path))
    async with app_client(database) as client:
        await sign_up(client, users)
        paper = (await client.put("/v1/onboarding/paper")).json()["profile_id"]
        items = (await client.get(f"/v1/source-catalog?paper_id={paper}")).json()["items"]
        assert [item["id"] for item in items] == ["operator-pick"]
        assert items[0]["name"] == "Operator Pick"
        assert items[0]["topic"] == "News"
        assert "config" not in items[0]

    empty = tmp_path / "empty.toml"
    empty.write_text("suggestions = []\n", encoding="utf-8")
    monkeypatch.setenv("TDT_SUGGESTED_SOURCES_FILE", str(empty))
    async with app_client(database) as client:
        await sign_up(client, users)
        paper = (await client.put("/v1/onboarding/paper")).json()["profile_id"]
        assert (await client.get(f"/v1/source-catalog?paper_id={paper}")).json()["items"] == []
        assert (await client.put("/v1/onboarding/paper")).status_code == 200


async def test_catalog_and_onboarding_require_authentication(api: httpx.AsyncClient) -> None:
    assert (await api.get("/v1/source-catalog")).status_code == 401
    assert (await api.put("/v1/onboarding/paper")).status_code == 401
    assert (await api.post("/v1/onboarding", json={})).status_code == 401
