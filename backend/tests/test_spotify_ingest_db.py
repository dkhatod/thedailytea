"""The Spotify source, end to end on a real Postgres (ADR-0118).

A user connects (the real sign-in flow against a fake Spotify account
service), adds a Spotify source, and the real ingest runs the real `spotify`
plugin: the host loads the connection through the source's owner, refreshes
the token and hands the plugin a token for that one fetch. Only the network is
faked, behind the real fetch-layer guard.

Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import datetime as dt
import json
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.connections import ProviderApp
from app.db import Database
from app.fetch import build_client
from app.plugins.host import LoadedPlugin
from app.services.ingest import IngestResult, run_ingest
from app.services.instance_app import from_settings
from app.services.plugin_quality import record_loaded_plugins
from app.services.sources import fetch_source_now
from app.worker import work_tick
from tests.connect_support import Stack, connect, expire_access_token, signed_in
from tests.feeds import PUBLIC
from tests.spotify_fake import CLIENT_ID, CLIENT_SECRET, REDIRECT_URI, FakeSpotify
from tests.support import app_settings
from tests.test_image_size import jpeg
from tests.test_plugin_spotify import NOW, FakeApi

pytestmark = [pytest.mark.slow, pytest.mark.usefixtures("pin_press_clock")]

SECRETS_KEY = "k" * 32
APPS = {
    "spotify": ProviderApp(
        client_id=CLIENT_ID, client_secret=CLIENT_SECRET, redirect_uri=REDIRECT_URI
    )
}


@pytest.fixture()
async def catalog(session: AsyncSession, plugins: dict[str, LoadedPlugin]) -> None:
    await record_loaded_plugins(session, (p.manifest for p in plugins.values()))
    await session.commit()


def world(fake: FakeSpotify, api: FakeApi) -> httpx.AsyncClient:
    """One client for both of Spotify's hosts, behind the real guard."""

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "i.scdn.co":
            # The ingest run measures the pictures a source states, so the album art is fetched
            # too. A CDN is not the Web API: its answer is a picture, never a provider refusal.
            return httpx.Response(
                200, content=jpeg(640, 640), headers={"content-type": "image/jpeg"}
            )

        on_account = request.url.host == "accounts.spotify.com" or request.url.path == "/v1/me"
        if on_account:
            return await fake._handle(request)
        auth = request.headers.get("authorization", "").removeprefix("Bearer ")
        if auth not in fake.access_tokens:
            api.record_refusal(request)
            return httpx.Response(401, json={"error": {"status": 401}})
        return api.handler(request)

    async def resolve(host: str, port: int) -> list[str]:
        return [PUBLIC]

    return build_client(inner=httpx.MockTransport(handler), resolver=resolve)


async def connected_source(
    stack: Stack, users: list[str]
) -> tuple[httpx.AsyncClient, uuid.UUID, str, uuid.UUID]:
    """A signed-in user with Ada's Spotify connected and one Spotify source."""
    client, user_id = await signed_in(stack, users)
    connected = await connect(stack, client)
    assert connected.status_code == 200, connected.text
    connection_id = connected.json()["connection"]["id"]
    added = await client.post(
        "/v1/sources/plugin",
        json={
            "plugin_id": "spotify",
            "config": {"connection_id": connection_id},
            "name": "Spotify · Ada",
        },
    )
    assert added.status_code == 201, added.text
    return client, user_id, connection_id, uuid.UUID(added.json()["source_id"])


async def _ingest(
    session: AsyncSession,
    plugins: dict[str, LoadedPlugin],
    stack: Stack,
    api: FakeApi,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    **kwargs: object,
) -> IngestResult:
    async with world(stack.fake, api) as http:
        options: dict[str, object] = {"secrets_key": SECRETS_KEY, "provider_apps": APPS}
        options.update(kwargs)
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins=plugins,
            http=http,
            now=lambda: NOW,
            **options,  # type: ignore[arg-type]
        )
    await session.commit()
    return result


async def _status(session: AsyncSession, connection_id: str) -> str:
    row = await session.execute(
        text("SELECT status FROM connections WHERE id = :id"), {"id": connection_id}
    )
    return row.scalar_one()


# --- adding a Spotify source ------------------------------------------------------


@pytest.mark.usefixtures("catalog")
async def test_a_spotify_source_is_added_with_its_connection(
    stack: Stack, users: list[str]
) -> None:
    client, _, connection_id, source_id = await connected_source(stack, users)
    settings = (await client.get(f"/v1/sources/{source_id}/settings")).json()
    assert settings["config"]["connection_id"] == connection_id
    assert settings["config"]["new_releases"] is True  # a default the add did not name
    assert settings["config"]["release_days"] == 14
    assert "access_token" not in json.dumps(settings)


@pytest.mark.usefixtures("catalog")
async def test_adding_the_same_account_twice_reuses_the_source(
    stack: Stack, users: list[str]
) -> None:
    client, _, connection_id, source_id = await connected_source(stack, users)
    again = await client.post(
        "/v1/sources/plugin",
        json={"plugin_id": "spotify", "config": {"connection_id": connection_id}, "name": "x"},
    )
    assert again.json()["source_id"] == str(source_id)
    assert again.json()["created"] is False


@pytest.mark.usefixtures("catalog")
async def test_another_users_connection_cannot_be_used_for_a_source(
    stack: Stack, users: list[str]
) -> None:
    _, _, ada_connection, _ = await connected_source(stack, users)
    bob, _ = await signed_in(stack, users)
    r = await bob.post(
        "/v1/sources/plugin",
        json={"plugin_id": "spotify", "config": {"connection_id": ada_connection}, "name": "x"},
    )
    assert r.status_code == 404
    listed = (await bob.get("/v1/profiles/default")).json()["id"]
    assert (await bob.get(f"/v1/profiles/{listed}/sources")).json() == []


@pytest.mark.usefixtures("catalog")
@pytest.mark.parametrize("connection_id", ["not-a-uuid", "00000000-0000-0000-0000-000000000000"])
async def test_a_connection_that_does_not_exist_is_refused(
    stack: Stack, users: list[str], connection_id: str
) -> None:
    client, _ = await signed_in(stack, users)
    r = await client.post(
        "/v1/sources/plugin",
        json={"plugin_id": "spotify", "config": {"connection_id": connection_id}, "name": "x"},
    )
    assert r.status_code in (404, 422), r.text


@pytest.mark.usefixtures("catalog")
async def test_a_source_needs_its_connection_id(stack: Stack, users: list[str]) -> None:
    client, _ = await signed_in(stack, users)
    r = await client.post(
        "/v1/sources/plugin", json={"plugin_id": "spotify", "config": {}, "name": "x"}
    )
    assert r.status_code == 422


@pytest.mark.usefixtures("catalog")
async def test_the_catalog_says_spotify_signs_in_with_spotify(
    stack: Stack, users: list[str]
) -> None:
    client, _ = await signed_in(stack, users)
    catalog = {p["id"]: p for p in (await client.get("/v1/plugins")).json()}
    assert catalog["spotify"]["auth_provider"] == "spotify"
    assert catalog["rss"]["auth_provider"] is None


# --- fetching ---------------------------------------------------------------------


@pytest.mark.usefixtures("catalog")
async def test_a_fetch_reads_the_account_and_stores_its_items(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, connection_id, source_id = await connected_source(stack, users)
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id)

    assert (result.status, result.error_code) == ("ok", None)
    assert result.items_new == 4  # three releases and one episode
    assert result.items_new == len(
        (
            await session.execute(
                text("SELECT 1 FROM items WHERE user_id = :u AND source_id = :s"),
                {"u": user_id, "s": source_id},
            )
        ).all()
    )
    assert await _status(session, connection_id) == "connected"
    # The plugin was signed in with a real access token, and the connection was
    # not refreshed: the stored one was still good.
    assert len(api.tokens) == 1 and next(iter(api.tokens)).startswith("Bearer access-")
    assert stack.fake.refresh_calls == 0


@pytest.mark.usefixtures("catalog")
async def test_a_worker_fetch_signs_the_plugin_in_with_the_instances_app(
    stack: Stack,
    database: Database,
    session: AsyncSession,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    """`work_tick` must carry the instance's apps all the way to the plugin.

    `run_ingest` tests pass APPS directly. A worker that drops the argument
    would fail every real Spotify source while those tests stayed green.
    """
    _, user_id, connection_id, source_id = await connected_source(stack, users)
    apps = from_settings(
        app_settings(connections=True)
    ).apps()  # the env form, as worker_main loads it
    assert "spotify" in apps
    await fetch_source_now(session, user_id=user_id, source_id=source_id, now=NOW, wait_s=0)

    api = FakeApi()
    async with world(stack.fake, api) as http:
        await work_tick(
            database.session_factory,
            "test-worker",
            plugins=plugins,
            http=http,
            secrets_key=SECRETS_KEY,
            provider_apps=apps,
        )

    run = (
        await session.execute(
            text("SELECT status, error_code FROM source_runs WHERE source_id = :s"),
            {"s": source_id},
        )
    ).one()
    assert run == ("ok", None)
    assert api.asked, "the worker never called the Spotify plugin"
    assert len(api.tokens) == 1
    assert next(iter(api.tokens)).startswith("Bearer access-")
    assert await _status(session, connection_id) == "connected"


@pytest.mark.usefixtures("catalog")
async def test_no_token_reaches_the_source_or_its_items(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, _, source_id = await connected_source(stack, users)
    api = FakeApi()
    await _ingest(session, plugins, stack, api, user_id, source_id)
    _, access_tokens = stack.fake.tokens_of("spotify_ada")
    refresh_tokens, _ = stack.fake.tokens_of("spotify_ada")

    config = (
        await session.execute(text("SELECT config FROM sources WHERE id = :s"), {"s": source_id})
    ).scalar_one()
    stored = json.dumps(config)
    versions = json.dumps(
        [
            tuple(map(str, row))
            for row in (
                await session.execute(
                    text("SELECT title, url, payload FROM item_versions WHERE user_id = :u"),
                    {"u": user_id},
                )
            ).all()
        ]
    )
    for secret in (*access_tokens, *refresh_tokens, CLIENT_SECRET):
        assert secret not in stored
        assert secret not in versions


@pytest.mark.usefixtures("catalog")
async def test_an_expired_token_is_refreshed_before_the_fetch(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, connection_id, source_id = await connected_source(stack, users)
    await expire_access_token(session, connection_id, at=NOW)
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id)

    assert result.status == "ok" and result.items_new == 4
    assert stack.fake.refresh_calls == 1
    assert len(api.tokens) == 1  # the new token, not the old one


@pytest.mark.usefixtures("catalog")
async def test_a_token_the_provider_refuses_is_refreshed_and_the_fetch_retried(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    """A 401 from the Web API is not the same as an expired stored token."""
    _, user_id, connection_id, source_id = await connected_source(stack, users)
    # The stored token has a future expiry, so the ordinary pre-fetch check
    # passes. Spotify no longer recognises it: that is only visible on a fetch.
    stack.fake.access_tokens.clear()
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id)

    assert (result.status, result.error_code) == ("ok", None)
    assert result.items_new == 4
    # The provider's guard refuses the first token before the plugin's fake
    # Web API sees it, so only the retried, refreshed token reaches the plugin.
    _, access = stack.fake.tokens_of("spotify_ada")
    assert len(access) == 1
    assert api.tokens == {f"Bearer {access[0]}"}
    assert api.refusals == ["/me/following"]  # the first token was refused once
    assert api.paths().count("/me/following") == 1  # one retry, not a loop
    assert stack.fake.refresh_calls == 1
    assert (
        await session.execute(
            text("SELECT 1 FROM items WHERE user_id = :u AND source_id = :s"),
            {"u": user_id, "s": source_id},
        )
    ).all() == [(1,)] * 4
    run = (
        await session.execute(
            text("SELECT status, error_code FROM source_runs WHERE source_id = :s"),
            {"s": source_id},
        )
    ).one()
    assert run == ("ok", None)
    assert await _status(session, connection_id) == "connected"


@pytest.mark.usefixtures("catalog")
async def test_an_allowlist_403_is_not_retried(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, _, source_id = await connected_source(stack, users)
    api = FakeApi()
    api.fail["/me/following"] = httpx.Response(403)
    result = await _ingest(session, plugins, stack, api, user_id, source_id)

    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert api.paths().count("/me/following") == 1
    assert stack.fake.refresh_calls == 0
    run = (
        await session.execute(
            text("SELECT status, error_code FROM source_runs WHERE source_id = :s"),
            {"s": source_id},
        )
    ).one()
    assert run == ("failed", "auth_required")


@pytest.mark.usefixtures("catalog")
async def test_a_second_401_still_fails_after_one_refresh(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, _, source_id = await connected_source(stack, users)
    api = FakeApi()
    api.fail["/me/following"] = httpx.Response(401)
    result = await _ingest(session, plugins, stack, api, user_id, source_id)

    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert api.paths().count("/me/following") == 2
    assert stack.fake.refresh_calls == 1


@pytest.mark.usefixtures("catalog")
async def test_access_revoked_at_spotify_asks_the_user_to_reconnect(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, connection_id, source_id = await connected_source(stack, users)
    await expire_access_token(session, connection_id, at=NOW)
    stack.fake.revoke_account("spotify_ada")
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id)

    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert api.asked == []  # the plugin was never called
    assert await _status(session, connection_id) == "needs_reconnect"
    run = (
        await session.execute(
            text("SELECT status, error_code, error_detail FROM source_runs WHERE source_id = :s"),
            {"s": source_id},
        )
    ).one()
    assert run == ("failed", "auth_required", "reconnect spotify")

    # And once that is known, later fetches do not call Spotify's account service at all.
    calls = stack.fake.token_calls
    again = await _ingest(session, plugins, stack, api, user_id, source_id)
    assert again.error_code == "auth_required" and stack.fake.token_calls == calls


@pytest.mark.usefixtures("catalog")
async def test_spotify_being_down_is_unreachable_and_keeps_the_connection(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, connection_id, source_id = await connected_source(stack, users)
    await expire_access_token(session, connection_id, at=NOW)
    stack.fake.down = True
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id)

    assert (result.status, result.error_code) == ("failed", "unreachable")
    assert await _status(session, connection_id) == "connected"

    stack.fake.down = False
    result = await _ingest(session, plugins, stack, api, user_id, source_id)
    assert result.status == "ok"


@pytest.mark.usefixtures("catalog")
async def test_a_disconnected_account_fails_the_source_until_it_is_connected_again(
    stack: Stack,
    session: AsyncSession,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    client, user_id, connection_id, source_id = await connected_source(stack, users)
    assert (await client.post(f"/v1/connections/{connection_id}/disconnect")).status_code == 200
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id)
    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert api.asked == []

    # The same Spotify account connects again: the same connection id, so the
    # source works again without being added again.
    again = await connect(stack, client)
    assert again.json()["connection"]["id"] == connection_id
    result = await _ingest(session, plugins, stack, api, user_id, source_id)
    assert result.status == "ok" and result.items_new == 4


@pytest.mark.usefixtures("catalog")
async def test_a_source_cannot_borrow_another_users_connection(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    """Even if a row were written pointing at someone else's connection."""
    _, _, ada_connection, _ = await connected_source(stack, users)
    bob, bob_id = await signed_in(stack, users)
    paper = (await bob.get("/v1/profiles/default")).json()["id"]
    assert paper
    source_id = uuid.uuid4()
    config = {"connection_id": ada_connection}
    await session.execute(
        text(
            "INSERT INTO sources (id, user_id, plugin_id, name, config, config_hash, tags)"
            " VALUES (:id, :u, 'spotify', 'stolen', CAST(:c AS jsonb), :h, '{}')"
        ),
        {"id": source_id, "u": bob_id, "c": json.dumps(config), "h": "x" * 64},
    )
    await session.commit()

    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, bob_id, source_id)
    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert api.asked == []


@pytest.mark.usefixtures("catalog")
async def test_an_instance_without_a_spotify_app_fails_the_source_plainly(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, _, source_id = await connected_source(stack, users)
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id, provider_apps={})
    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert api.asked == []


@pytest.mark.usefixtures("catalog")
async def test_a_source_that_lost_its_connection_id_fails_without_calling_spotify(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, _, source_id = await connected_source(stack, users)
    await session.execute(
        text("UPDATE sources SET config = config - 'connection_id' WHERE id = :s"),
        {"s": source_id},
    )
    await session.commit()
    api = FakeApi()
    result = await _ingest(session, plugins, stack, api, user_id, source_id)
    assert (result.status, result.error_code) == ("failed", "auth_required")
    assert api.asked == [] and stack.fake.refresh_calls == 0


@pytest.mark.usefixtures("catalog")
async def test_deleting_the_connection_row_fails_the_source_not_the_worker(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, connection_id, source_id = await connected_source(stack, users)
    await session.execute(text("DELETE FROM connections WHERE id = :c"), {"c": connection_id})
    await session.commit()
    result = await _ingest(session, plugins, stack, FakeApi(), user_id, source_id)
    assert (result.status, result.error_code) == ("failed", "auth_required")


@pytest.mark.usefixtures("catalog")
async def test_a_second_fetch_with_nothing_new_stores_nothing(
    stack: Stack, session: AsyncSession, plugins: dict[str, LoadedPlugin], users: list[str]
) -> None:
    _, user_id, _, source_id = await connected_source(stack, users)
    await _ingest(session, plugins, stack, FakeApi(), user_id, source_id)
    second = await _ingest(session, plugins, stack, FakeApi(), user_id, source_id)
    assert second.status == "ok" and second.items_seen == 4 and second.items_new == 0


def test_the_fixed_clock_is_in_the_release_window() -> None:
    """Guard for these tests: the fake releases are dated against `NOW`."""
    assert dt.datetime(2026, 11, 10, 12, 0, tzinfo=dt.UTC) == NOW
