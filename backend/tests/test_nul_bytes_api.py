"""The NUL-byte class across free-text creation paths (real Postgres, real routes).

Postgres text/jsonb cannot store a NUL byte, and schemathesis now generates
them. A schema-valid string carrying one must answer the coded 4xx its
surface already uses — never the psycopg 500 the fuzz found on paper
creation (seed 777) — and must store nothing. Each case tries the NUL at
the start, middle and end of the value, then proves normal text still
works. Surfaces that already refuse or sanitize by construction (closed
sets, host regexes, encrypted secrets) are pinned where the class could
regress into them.
"""

from __future__ import annotations

import copy
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from app.plugins.host import PluginHost
from app.services.plugins import record_loaded_plugins
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.feeds import REPO_ROOT
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
_CREATED: list[uuid.UUID] = []
_SWEEP = (
    "DELETE FROM instance_secrets",
    "DELETE FROM weather_prefs WHERE user_id = ANY(:ids)",
    "DELETE FROM note_marks WHERE user_id = ANY(:ids)",
    "DELETE FROM note_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM notes WHERE user_id = ANY(:ids)",
    "DELETE FROM profile_desks WHERE user_id = ANY(:ids)",
    "DELETE FROM item_highlights WHERE user_id = ANY(:ids)",
    "DELETE FROM item_reads WHERE user_id = ANY(:ids)",
    "DELETE FROM profile_item_seen WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_cuts WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_items WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_page_plans WHERE user_id = ANY(:ids)",
    "DELETE FROM editions WHERE user_id = ANY(:ids)",
    "DELETE FROM profile_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM profiles WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM recipes WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)

RECIPE = {
    "url": "https://example.com/list",
    "items": "article",
    "fields": {"title": {"selector": "h2"}, "url": {"selector": "a", "attr": "href"}},
}

# A NUL at the start, in the middle, and at the end of a value.
AT_EDGES = ("{}base", "ba{}se", "base{}")


def _at_edges(template: str) -> list[str]:
    return [template.format("\x00")]


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    await app.state.engine.dispose()
    await session.rollback()
    if _CREATED:
        for statement in _SWEEP:
            await session.execute(text(statement), {"ids": _CREATED})
        _CREATED.clear()
    await session.commit()


@pytest.fixture()
async def catalog(session: AsyncSession) -> AsyncIterator[None]:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    await record_loaded_plugins(session, (p.manifest for p in loaded))
    await session.commit()
    yield


async def _reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session, username=f"n{uuid.uuid4().hex[:12]}", password="abcd")
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)
    _CREATED.append(user_id)
    return user_id


async def _paper_and_source(
    client: httpx.AsyncClient, session: AsyncSession
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    user_id = await _reader(client, session)
    paper = await seed_profile(session, user_id=user_id)
    source = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(session, user_id=user_id, profile_id=paper, source_id=source, alias="alpha")
    await session.commit()
    return user_id, paper, source


async def _version(session: AsyncSession, user_id: uuid.UUID, source: uuid.UUID) -> uuid.UUID:
    _item, version = await seed_item(
        session,
        user_id=user_id,
        source_id=source,
        external_id=f"np{uuid.uuid4().hex[:8]}",
        title="Story",
        url=f"https://a.example/{uuid.uuid4().hex[:8]}",
        published_at=datetime.now(UTC) - timedelta(hours=1),
    )
    await session.commit()
    return version


async def test_a_feed_url_with_a_nul_in_its_path_or_query_is_refused_and_not_stored(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The host is regex-checked, but path/query were carried into the stored
    config (jsonb) verbatim."""
    _user, paper, _source = await _paper_and_source(client, session)
    for url in _at_edges("https://example.com/{}feed.atom"):
        refused = await client.post("/v1/sources/feed", json={"url": url, "verify": False})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_source"
        assert "\x00" not in refused.text
    refused = await client.post(
        "/v1/sources/feed",
        json={"url": "https://example.com/feed.atom?q=a\x00b", "verify": False},
    )
    assert refused.status_code == 422, refused.text
    rows = (await client.get(f"/v1/profiles/{paper}/sources")).json()
    assert [row["alias"] for row in rows] == ["alpha"]

    created = await client.post(
        "/v1/sources/feed", json={"url": "https://example.com/feed.atom", "verify": False}
    )
    assert created.status_code == 201, created.text


async def test_a_source_name_with_a_nul_is_refused_on_every_follow_path(
    client: httpx.AsyncClient, session: AsyncSession, catalog: None
) -> None:
    user, paper, _source = await _paper_and_source(client, session)
    for name in _at_edges("{}Name"):
        refused = await client.post(
            "/v1/sources/substack",
            json={"handle_or_url": "slowboring", "name": name, "verify": False},
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_source"
    for index, name in enumerate(_at_edges("{}Name")):
        refused = await client.post(
            "/v1/sources/plugin",
            json={
                "plugin_id": "all_events",
                "config": {"city": f"nameprobe{index}"},
                "name": name,
                "verify": False,
            },
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_source"
    names = [row["name"] for row in (await client.get(f"/v1/profiles/{paper}/sources")).json()]
    assert names == ["alpha"]
    assert user is not None


async def test_a_plugin_alias_with_a_nul_is_refused_and_not_stored(
    client: httpx.AsyncClient, session: AsyncSession, catalog: None
) -> None:
    _user, paper, _source = await _paper_and_source(client, session)
    for index, alias in enumerate(_at_edges("{}alias")):
        refused = await client.post(
            "/v1/sources/plugin",
            json={
                "plugin_id": "all_events",
                "config": {"city": f"aliasprobe{index}"},
                "name": "Fine",
                "alias": alias,
                "verify": False,
            },
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_source"
    rows = (await client.get(f"/v1/profiles/{paper}/sources")).json()
    assert [row["alias"] for row in rows] == ["alpha"]


async def test_a_channel_with_a_nul_is_refused_at_every_door_and_changes_nothing(
    client: httpx.AsyncClient, session: AsyncSession, catalog: None
) -> None:
    """One guard in `normalize_channels` covers adding, setting and bulk
    channels — the whitespace squeeze alone lets a NUL through."""
    _user, paper, source = await _paper_and_source(client, session)
    for tag in _at_edges("{}tech"):
        refused = await client.put(f"/v1/sources/{source}/tags", json={"tags": [tag]})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_channel"
        refused = await client.put(
            "/v1/sources/tags", json={"source_ids": [str(source)], "add": [tag]}
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_channel"
        refused = await client.post(
            "/v1/sources/feed",
            json={"url": "https://example.org/rss", "verify": False, "tags": [tag]},
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_channel"
    rows = (await client.get(f"/v1/profiles/{paper}/sources")).json()
    assert rows[0]["channels"] == []

    assert (
        await client.put(f"/v1/sources/{source}/tags", json={"tags": ["Tech"]})
    ).status_code == 200


async def test_a_plugin_config_with_a_nul_is_refused_at_create_and_at_edit(
    client: httpx.AsyncClient, session: AsyncSession, catalog: None
) -> None:
    """A plain-string schema field (all_events' timezone) carries a NUL past
    JSON-Schema validation into the jsonb column."""
    _user, _paper, _source = await _paper_and_source(client, session)
    for index, timezone in enumerate(_at_edges("{}UTC")):
        refused = await client.post(
            "/v1/sources/plugin",
            json={
                "plugin_id": "all_events",
                "config": {"city": f"tzprobe{index}", "timezone": timezone},
                "name": "Fine",
                "verify": False,
            },
        )
        assert refused.status_code == 422, refused.text
        body = refused.json()
        assert body["code"] == "invalid_config"
        assert {"field": "timezone", "code": "bad_value"} in body["errors"]
        assert "\x00" not in refused.text

    added = await client.post(
        "/v1/sources/plugin",
        json={
            "plugin_id": "all_events",
            "config": {"city": "tzeditprobe"},
            "name": "Fine",
            "verify": False,
        },
    )
    assert added.status_code == 201, added.text
    source_id = added.json()["source_id"]
    refused = await client.put(
        f"/v1/sources/{source_id}/settings",
        json={"config": {"city": "tzeditprobe", "timezone": "UT\x00C"}},
    )
    assert refused.status_code == 422, refused.text
    body = refused.json()
    assert body["code"] == "invalid_settings"
    assert {"field": "timezone", "code": "bad_value"} in body["errors"]
    stored = (await client.get(f"/v1/sources/{source_id}/settings")).json()
    assert stored["config"]["timezone"] == "UTC"


async def test_a_secret_value_with_a_nul_is_stored_encrypted_never_as_text(
    client: httpx.AsyncClient, session: AsyncSession, catalog: None
) -> None:
    """Secrets never reach a text/jsonb column: they are Fernet-encrypted
    bytes, so a NUL in one is stored safely and the value is never returned."""
    _user, _paper, _source = await _paper_and_source(client, session)
    added = await client.post(
        "/v1/sources/plugin",
        json={
            "plugin_id": "youtube",
            "config": {"url": "https://www.youtube.com/@probechannel"},
            "name": "Probe channel",
            "verify": False,
        },
    )
    assert added.status_code == 201, added.text
    source_id = added.json()["source_id"]
    saved = await client.put(
        f"/v1/sources/{source_id}/settings",
        json={
            "config": {"url": "https://www.youtube.com/@probechannel"},
            "secrets": {"api_key": "a\x00b-secret"},
        },
    )
    assert saved.status_code == 200, saved.text
    settings = (await client.get(f"/v1/sources/{source_id}/settings")).json()
    assert settings["secrets"]["api_key"] == {"set": True}
    assert "a\x00b-secret" not in saved.text


async def test_a_paper_source_desk_with_a_nul_is_refused_like_a_blank_one(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """This surface's contract for a bad desk value is 400 (blank desk and
    unknown treatment already answer so); a NUL joins the same refusal."""
    _user, paper, source = await _paper_and_source(client, session)
    for desk in _at_edges("{}News"):
        refused = await client.put(f"/v1/profiles/{paper}/sources/{source}", json={"desk": desk})
        assert refused.status_code == 400, refused.text
    page = (await client.get(f"/v1/profiles/{paper}/library/sources")).json()
    assert page["items"][0]["desk"] is None


async def test_highlight_text_with_a_nul_is_refused_and_not_stored(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A quote on a body-less version is unverified by design and a comment
    is never verified, so both must be refused on their own text."""
    user, _paper, source = await _paper_and_source(client, session)
    version = await _version(session, user, source)
    for index, quote in enumerate(_at_edges("{}ab")):
        refused = await client.post(
            "/v1/highlights",
            json={
                "item_version_id": str(version),
                "block_index": index,
                "start_offset": 0,
                "end_offset": 2,
                "quote": quote,
                "colour": "amber",
            },
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "highlight_text"
    for index, note in enumerate(_at_edges("{}note")):
        refused = await client.post(
            "/v1/highlights",
            json={
                "item_version_id": str(version),
                "block_index": 10 + index,
                "start_offset": 0,
                "end_offset": 2,
                "quote": "ab",
                "colour": "amber",
                "note": note,
            },
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "highlight_text"
    assert (await client.get(f"/v1/items/{version}/highlights")).json() == {"items": []}

    clean = await client.post(
        "/v1/highlights",
        json={
            "item_version_id": str(version),
            "block_index": 20,
            "start_offset": 0,
            "end_offset": 2,
            "quote": "ab",
            "colour": "amber",
        },
    )
    assert clean.status_code == 201, clean.text
    refused = await client.patch(f"/v1/highlights/{clean.json()['id']}", json={"note": "x\x00y"})
    assert refused.status_code == 422, refused.text
    assert refused.json()["code"] == "highlight_text"
    listed = (await client.get(f"/v1/items/{version}/highlights")).json()["items"]
    assert [row["note"] for row in listed] == [None]


async def test_note_text_with_a_nul_is_refused_and_not_stored(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    for title in _at_edges("{}Title"):
        refused = await client.post("/v1/notes", json={"title": title})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_note"
    refused = await client.post("/v1/notes", json={"title": "\x00"})
    assert refused.status_code == 422, refused.text
    for body in _at_edges("{}body"):
        refused = await client.post("/v1/notes", json={"title": "Any", "body": body})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_note"
    for properties in (
        [{"k": "v\x00"}],
        [{"k\x00ey": "v"}],
        [{"k": ["v\x00"]}],
        [{"k": {"inner": "v\x00"}}],
    ):
        refused = await client.post("/v1/notes", json={"title": "Any", "properties": properties})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_note"
    assert (await client.get("/v1/notes")).json() == {"items": []}

    clean = await client.post("/v1/notes", json={"title": "Clean", "body": "fine"})
    assert clean.status_code == 201, clean.text
    note_id = clean.json()["id"]
    for payload in (
        {"title": "t\x00z"},
        {"body": "x\x00y"},
        {"properties": [{"k": "v\x00"}]},
    ):
        refused = await client.patch(f"/v1/notes/{note_id}", json=payload)
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_note"
    stored = (await client.get(f"/v1/notes/{note_id}")).json()
    assert stored["title"] == "Clean"
    assert stored["body"] == "fine"
    assert stored["properties"] == []


async def test_a_recipe_with_a_nul_is_refused_and_not_stored(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    for name in _at_edges("{}Recipe"):
        refused = await client.post("/v1/recipes", json={"name": name, "recipe": RECIPE})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_recipe"
    bad_selector = copy.deepcopy(RECIPE)
    bad_selector["fields"]["title"]["selector"] = "h\x002"
    refused = await client.post("/v1/recipes", json={"name": "DocProbe", "recipe": bad_selector})
    assert refused.status_code == 422, refused.text
    body = refused.json()
    assert body["code"] == "invalid_recipe"
    assert {"field": "fields.title.selector", "code": "bad_value"} in body["errors"]
    bad_url = copy.deepcopy(RECIPE)
    bad_url["url"] = "https://example.com/\x00x"
    refused = await client.post("/v1/recipes", json={"name": "DocProbe2", "recipe": bad_url})
    assert refused.status_code == 422, refused.text
    assert {"field": "url", "code": "bad_value"} in refused.json()["errors"]
    assert (await client.get("/v1/recipes")).json() == []

    clean = await client.post("/v1/recipes", json={"name": "Clean", "recipe": RECIPE})
    assert clean.status_code == 201, clean.text
    recipe_id = clean.json()["id"]
    refused = await client.patch(f"/v1/recipes/{recipe_id}", json={"name": "Re\x00named"})
    assert refused.status_code == 422, refused.text
    assert refused.json()["code"] == "invalid_recipe"
    refused = await client.patch(f"/v1/recipes/{recipe_id}", json={"recipe": bad_selector})
    assert refused.status_code == 422, refused.text
    assert {"field": "fields.title.selector", "code": "bad_value"} in refused.json()["errors"]
    stored = (await client.get("/v1/recipes")).json()
    assert [(row["name"], row["recipe"]) for row in stored] == [("Clean", RECIPE)]


async def test_a_weather_label_with_a_nul_is_refused_and_not_stored(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    token = (await client.get("/v1/me/weather")).json()["write_token"]
    for label in _at_edges("{}Town"):
        refused = await client.put(
            "/v1/me/weather",
            json={
                "location": {"version": 1, "label": label, "latitude": 1.0, "longitude": 2.0},
                "unit": "F",
            },
            headers={"X-Weather-Token": token},
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_weather_prefs"
    saved = (await client.get("/v1/me/weather")).json()
    assert saved["saved"] is False
    assert saved["preferences"]["location"] is None


async def test_a_signup_email_with_a_nul_is_refused_and_creates_no_user(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    username = f"nulemail{uuid.uuid4().hex[:8]}"
    for email in _at_edges("{}@example.com"):
        refused = await client.post(
            "/v1/signup",
            json={
                "username": username,
                "password": "correct horse battery staple",
                "email": email,
            },
        )
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_email"
    created = await client.post(
        "/v1/signup",
        json={
            "username": username,
            "password": "correct horse battery staple",
            "email": "fine@example.com",
        },
    )
    assert created.status_code == 201, created.text
    _CREATED.append(uuid.UUID(created.json()["id"]))


async def test_a_signup_password_with_a_nul_is_hashed_not_stored_as_text(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A password is never stored as text — only its hash is — so a NUL in
    one is safe by construction and login still works."""
    username = f"nulpass{uuid.uuid4().hex[:8]}"
    password = "correct \x00 horse battery staple"
    created = await client.post(
        "/v1/signup", json={"username": username, "password": password, "email": None}
    )
    assert created.status_code == 201, created.text
    _CREATED.append(uuid.UUID(created.json()["id"]))
    client.cookies.clear()
    logged_in = await client.post("/v1/login", json={"username": username, "password": password})
    assert logged_in.status_code == 200, logged_in.text


async def test_an_instance_app_with_a_nul_is_stored_encrypted(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The connected-app values (admin-only) are encrypted bytes at rest,
    never text/jsonb, so a NUL cannot reach a column that forbids it."""
    user_id = await _reader(client, session)
    await session.execute(text("UPDATE users SET role = 'admin' WHERE id = :u"), {"u": user_id})
    await session.commit()
    stored = await client.put(
        "/v1/instance/connected-app",
        json={
            "client_id": "a\x00b-client-id",
            "client_secret": "a\x00b-secret",
            "public_base_url": "https://tea.example.com",
        },
    )
    assert stored.status_code == 204, stored.text
    card = next(
        row
        for row in (await client.get("/v1/connections/providers")).json()
        if row["provider"] == "spotify"
    )
    assert card["configured"] is True
    assert card["source"] == "database"
    assert "a\x00b-secret" not in stored.text


async def test_an_item_search_query_with_a_nul_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Search stores nothing, but its text parameter reached Postgres as one
    and answered 500; no stored text can contain a NUL, so refusing the
    query loses no match."""
    await _reader(client, session)
    for query in _at_edges("{}term"):
        refused = await client.post("/v1/items/search", json={"query": query})
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "validation_error"
    clean = await client.post("/v1/items/search", json={"query": "term"})
    assert clean.status_code == 200, clean.text
    assert clean.json()["items"] == []
