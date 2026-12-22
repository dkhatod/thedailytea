"""Source settings, against a real Postgres (docs/adr/0014).

Drives the real API, the real ingest service and the real RSS plugin. Only
the network is faked (`tests.feeds.FakeWeb`). Secrets are proven with the
test-only `secretdemo` plugin (`tests/fixtures/plugins`), since no real
plugin declares one yet.

Marked `slow`: the `(user_id, plugin_id, config_hash)` dedup index, `bytea`
secrets and the append-only `item_versions` invariant are Postgres behaviour
(docs/testing-and-deployment.md §1).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sources import config_hash
from app.plugins.host import LoadedPlugin, PluginHost
from app.repositories.sources import SourceRepository
from app.services.ingest import run_ingest
from app.services.plugins import record_loaded_plugins
from tests.feeds import REPO_ROOT, FakeWeb, feed, sign_up
from tests.support import app_settings

pytestmark = pytest.mark.slow

FIXTURE_PLUGINS = Path(__file__).parent / "fixtures" / "plugins"
TOKEN = "tok-3f9c-not-for-display"
REQUIRED_ERROR = {"field": "token", "code": "required", "pointer": "/config/token"}
SECRET_IN_CONFIG_ERROR = {"field": "token", "code": "secret_in_config", "pointer": "/config/token"}


@pytest.fixture(scope="module")
def all_plugins() -> dict[str, LoadedPlugin]:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins", FIXTURE_PLUGINS).discover()
    assert not skipped, skipped
    return {p.manifest.id: p for p in loaded}


@pytest.fixture()
async def catalog(
    session: AsyncSession, all_plugins: dict[str, LoadedPlugin]
) -> AsyncIterator[None]:
    """What the worker writes at start-up, so the API can find the schemas."""
    await record_loaded_plugins(session, (p.manifest for p in all_plugins.values()))
    await session.commit()
    yield


async def _paper_with_source(api: httpx.AsyncClient, users: list[str], handle: str) -> dict:
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": handle})
    assert r.status_code == 201, r.text
    return r.json()


async def _secret_source(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    """A `secretdemo` source with no token yet. No API adds one, so insert it."""
    config = {"url": "https://private.example/api"}
    source_id, *_ = await SourceRepository(session, user_id=user_id).create_or_unarchive(
        plugin_id="secretdemo",
        name="Private",
        config=config,
        config_hash=config_hash(config),
        tags=[],
    )
    await session.commit()
    return source_id


async def _row(session: AsyncSession, source_id: uuid.UUID | str) -> dict:
    row = await session.execute(
        text("SELECT config, config_hash, secrets_encrypted FROM sources WHERE id = :id"),
        {"id": source_id},
    )
    return dict(row.mappings().one())


# --- RSS: the generated form's data, and the identity it must not disturb --------


async def test_get_returns_schema_and_config(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    added = await _paper_with_source(api, users, "demo")
    r = await api.get(f"/v1/sources/{added['source_id']}/settings")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["plugin_id"] == "substack"
    # Where it came from, then the kind the plugin emits (ADR-0046 §3).
    assert body["tags"] == ["substack", "article"]
    assert body["health"] == "unknown"  # not fetched yet
    assert body["config"] == {"url": added["feed_url"]}
    assert body["config_schema"]["properties"]["url"]["readOnly"] is True
    # The substack plugin's optional login (ADR-0044): declared, not set.
    assert body["secrets"] == {"session_cookie": {"set": False}}


async def test_put_replaces_config_without_changing_identity(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str], catalog: None
) -> None:
    added = await _paper_with_source(api, users, "demo")
    source_id = added["source_id"]
    before = await _row(session, source_id)

    r = await api.put(
        f"/v1/sources/{source_id}/settings",
        json={"config": {"url": added["feed_url"], "full_text": False, "include_images": False}},
    )
    assert r.status_code == 200, r.text
    assert r.json()["config"] == {
        "url": added["feed_url"],
        "full_text": False,
        "include_images": False,
    }
    after = await _row(session, source_id)
    assert after["config_hash"] == before["config_hash"]  # never "a different source"


async def test_url_is_read_only(api: httpx.AsyncClient, users: list[str], catalog: None) -> None:
    added = await _paper_with_source(api, users, "demo")
    r = await api.put(
        f"/v1/sources/{added['source_id']}/settings",
        json={"config": {"url": "https://other.substack.com/feed"}},
    )
    assert r.status_code == 422
    assert r.json()["code"] == "invalid_settings"
    assert r.json()["errors"] == [{"field": "url", "code": "read_only", "pointer": "/config/url"}]


async def test_invalid_config_names_each_field(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    added = await _paper_with_source(api, users, "demo")
    r = await api.put(
        f"/v1/sources/{added['source_id']}/settings",
        json={"config": {"full_text": "nope", "full_txt": False}},
    )
    assert r.status_code == 422
    assert r.json()["errors"] == [
        {"field": "full_text", "code": "type", "pointer": "/config/full_text"},
        {"field": "full_txt", "code": "additionalProperties", "pointer": "/config/full_txt"},
    ]


async def test_unknown_request_fields_are_rejected(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    added = await _paper_with_source(api, users, "demo")
    r = await api.put(f"/v1/sources/{added['source_id']}/settings", json={"config": {}, "extra": 1})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"


# --- Scoping: 404, never 403 ------------------------------------------------------


async def test_another_users_source_is_404(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    added = await _paper_with_source(api, users, "demo")
    api.cookies.clear()
    await sign_up(api, users)
    url = f"/v1/sources/{added['source_id']}/settings"
    assert (await api.get(url)).status_code == 404
    assert (await api.put(url, json={"config": {}})).status_code == 404


async def test_a_nonexistent_source_is_404(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    await sign_up(api, users)
    assert (await api.get(f"/v1/sources/{uuid.uuid4()}/settings")).status_code == 404


async def test_settings_require_a_session(
    api: httpx.AsyncClient, users: list[str], catalog: None
) -> None:
    added = await _paper_with_source(api, users, "demo")
    api.cookies.clear()
    assert (await api.get(f"/v1/sources/{added['source_id']}/settings")).status_code == 401


# --- Secrets: write-only ----------------------------------------------------------


async def test_a_secret_is_stored_encrypted_and_never_returned(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str], catalog: None
) -> None:
    user_id = await sign_up(api, users)
    source_id = await _secret_source(session, user_id)
    url = f"/v1/sources/{source_id}/settings"

    r = await api.get(url)
    assert r.json()["secrets"] == {"token": {"set": False}}

    r = await api.put(url, json={"config": {"limit": 5}, "secrets": {"token": TOKEN}})
    assert r.status_code == 200, r.text
    assert TOKEN not in r.text
    assert r.json()["secrets"] == {"token": {"set": True}}
    assert "token" not in r.json()["config"]

    r = await api.get(url)
    assert TOKEN not in r.text
    assert r.json()["secrets"] == {"token": {"set": True}}

    row = await _row(session, source_id)
    assert "token" not in row["config"]
    assert row["secrets_encrypted"] is not None
    assert TOKEN.encode() not in bytes(row["secrets_encrypted"])


async def test_a_secret_is_kept_when_left_out_and_cleared_with_null(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str], catalog: None
) -> None:
    user_id = await sign_up(api, users)
    source_id = await _secret_source(session, user_id)
    url = f"/v1/sources/{source_id}/settings"
    await api.put(url, json={"config": {}, "secrets": {"token": TOKEN}})

    r = await api.put(url, json={"config": {"limit": 3}})  # token left out: kept
    assert r.status_code == 200, r.text
    assert r.json()["secrets"] == {"token": {"set": True}}

    # Clearing a required secret is refused; the stored one stays.
    r = await api.put(url, json={"config": {}, "secrets": {"token": None}})
    assert r.status_code == 422
    assert r.json()["errors"] == [REQUIRED_ERROR]


async def test_a_secret_cannot_be_smuggled_through_config(
    api: httpx.AsyncClient, session: AsyncSession, users: list[str], catalog: None
) -> None:
    user_id = await sign_up(api, users)
    source_id = await _secret_source(session, user_id)
    r = await api.put(f"/v1/sources/{source_id}/settings", json={"config": {"token": TOKEN}})
    assert r.status_code == 422
    assert r.json()["errors"] == [SECRET_IN_CONFIG_ERROR]
    assert TOKEN not in r.text


async def test_ingest_hands_the_decrypted_secret_to_the_plugin(
    api: httpx.AsyncClient,
    session: AsyncSession,
    web: FakeWeb,
    users: list[str],
    catalog: None,
    all_plugins: dict[str, LoadedPlugin],
) -> None:
    user_id = await sign_up(api, users)
    source_id = await _secret_source(session, user_id)
    await api.put(
        f"/v1/sources/{source_id}/settings", json={"config": {}, "secrets": {"token": TOKEN}}
    )
    seen = all_plugins["secretdemo"].module.seen
    seen.clear()

    key = app_settings().secrets_key.get_secret_value()
    async with web.client() as http:
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins=all_plugins,
            http=http,
            secrets_key=key,
        )
        assert result.status == "ok"
        assert seen == [{"url": "https://private.example/api", "token": TOKEN}]

        # Without the key the plugin is never called with a half config.
        result = await run_ingest(
            session, user_id=user_id, source_id=source_id, plugins=all_plugins, http=http
        )
    await session.commit()
    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert len(seen) == 1


# --- End to end: a changed setting affects only the next fetch -------------------


async def test_changed_setting_affects_only_the_next_fetch(
    api: httpx.AsyncClient,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
    catalog: None,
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

    versions = text(
        "SELECT id, title, payload FROM item_versions WHERE user_id = :u ORDER BY title"
    )
    before = (await session.execute(versions, {"u": user_id})).mappings().one()
    assert "body" in before["payload"]

    r = await api.put(
        f"/v1/sources/{source_id}/settings",
        json={"config": {"url": added["feed_url"], "full_text": False}},
    )
    assert r.status_code == 200, r.text

    web.bodies["demo.substack.com"] = feed(("one", "First post"), ("two", "Second post"))
    async with web.client() as http:
        result = await run_ingest(
            session, user_id=user_id, source_id=source_id, plugins=plugins, http=http
        )
    await session.commit()
    # The setting changed what is extracted, so both re-fetched items get a
    # new version (docs/adr/0013).
    assert (result.items_seen, result.items_new) == (2, 2)

    rows = (await session.execute(versions, {"u": user_id})).mappings().all()
    old = next(row for row in rows if row["id"] == before["id"])
    assert old == before  # immutability: the stored version is untouched
    new = [row for row in rows if row["id"] != before["id"]]
    assert [row["title"] for row in new] == ["First post", "Second post"]
    assert all("body" not in row["payload"] for row in new)


# --- Substack paid posts (ADR-0043) ---------------------------------------------


async def test_paid_substack_posts_are_skipped_until_the_source_includes_them(
    api: httpx.AsyncClient,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
    catalog: None,
) -> None:
    added = await _paper_with_source(api, users, "demo")
    source_id = added["source_id"]
    user_id = (
        await session.execute(text("SELECT user_id FROM sources WHERE id = :id"), {"id": source_id})
    ).scalar_one()
    settings = (await api.get(f"/v1/sources/{source_id}/settings")).json()
    assert settings["plugin_id"] == "substack"
    assert settings["config_schema"]["properties"]["include_paid"]["default"] is False

    web.bodies["demo.substack.com"] = feed(
        ("free-one", "Free one"), ("paid-one", "Paid one"), generator="Substack"
    )
    web.bodies["demo.substack.com/api/v1/archive"] = (
        b'[{"slug": "free-one", "audience": "everyone"},'
        b' {"slug": "paid-one", "audience": "only_paid"}]'
    )
    stored = text("SELECT title FROM item_versions WHERE user_id = :u ORDER BY title")

    async with web.client() as http:
        await run_ingest(session, user_id=user_id, source_id=source_id, plugins=plugins, http=http)
    await session.commit()
    assert (await session.execute(stored, {"u": user_id})).scalars().all() == ["Free one"]

    r = await api.put(
        f"/v1/sources/{source_id}/settings",
        json={"config": {"url": added["feed_url"], "include_paid": True}},
    )
    assert r.status_code == 200, r.text

    async with web.client() as http:
        await run_ingest(session, user_id=user_id, source_id=source_id, plugins=plugins, http=http)
    await session.commit()
    assert (await session.execute(stored, {"u": user_id})).scalars().all() == [
        "Free one",
        "Paid one",
    ]


async def test_a_subscriber_login_brings_paid_substack_posts_in_full(
    api: httpx.AsyncClient,
    session: AsyncSession,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
    catalog: None,
) -> None:
    """ADR-0044: the login is a write-only secret, decrypted only for the fetch."""
    login = "s%3Asubscriber-login-not-for-display"
    added = await _paper_with_source(api, users, "demo")
    source_id = added["source_id"]
    user_id = (
        await session.execute(text("SELECT user_id FROM sources WHERE id = :id"), {"id": source_id})
    ).scalar_one()

    r = await api.put(
        f"/v1/sources/{source_id}/settings",
        json={
            "config": {"url": added["feed_url"], "include_paid": True},
            "secrets": {"session_cookie": login},
        },
    )
    assert r.status_code == 200, r.text
    assert login not in r.text
    assert r.json()["secrets"] == {"session_cookie": {"set": True}}
    assert login not in (await api.get(f"/v1/sources/{source_id}/settings")).text

    web.bodies["demo.substack.com"] = feed(
        ("free-two", "Free two"), ("paid-two", "Paid two"), generator="Substack"
    )
    web.bodies["demo.substack.com/api/v1/archive"] = (
        b'[{"slug": "free-two", "audience": "everyone"},'
        b' {"slug": "paid-two", "audience": "only_paid"}]'
    )
    web.bodies["demo.substack.com/api/v1/user/profile/self"] = b'{"id": 1}'  # signed in
    web.bodies["demo.substack.com/api/v1/posts/paid-two"] = (
        b'{"slug": "paid-two", "body_html": "<p>Everything a subscriber reads.</p>"}'
    )
    key = app_settings().secrets_key.get_secret_value()
    async with web.client() as http:
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins=plugins,
            http=http,
            secrets_key=key,
        )
    await session.commit()
    assert result.status == "ok", result

    rows = (
        (
            await session.execute(
                text("SELECT title, payload FROM item_versions WHERE user_id = :u ORDER BY title"),
                {"u": user_id},
            )
        )
        .mappings()
        .all()
    )
    bodies = {row["title"]: row["payload"]["body"][0]["text"] for row in rows}
    assert bodies == {"Free two": "Body of Free two.", "Paid two": "Everything a subscriber reads."}
    assert all(login not in json.dumps(row["payload"]) for row in rows)
