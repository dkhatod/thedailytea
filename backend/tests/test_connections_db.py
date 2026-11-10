"""Connected accounts, end to end on a real Postgres (ADR-0111).

Drives the real API, services, repositories and fetch-layer guard. Only the
network is faked (`tests/spotify_fake.py` stands in for Spotify's account
service). Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.connections import NeedsReconnectError, ProviderApp, ProviderUnavailableError
from app.core.source_secrets import decrypt_secrets
from app.db import Database
from app.main import create_app
from app.services.connections import access_token
from tests.feeds import sign_up
from tests.spotify_fake import CLIENT_ID, CLIENT_SECRET, REDIRECT_URI, FakeSpotify
from tests.support import app_settings

pytestmark = pytest.mark.slow

SECRETS_KEY = "k" * 32
APP = ProviderApp(client_id=CLIENT_ID, client_secret=CLIENT_SECRET, redirect_uri=REDIRECT_URI)


@dataclass
class Stack:
    app: FastAPI
    fake: FakeSpotify
    clients: list[httpx.AsyncClient]

    def new_client(self) -> httpx.AsyncClient:
        """A browser: its own cookie jar, so its own signed-in user."""
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://test"
        )
        self.clients.append(client)
        return client


@pytest.fixture()
async def stack(database: Database) -> AsyncIterator[Stack]:
    """The app with Spotify set up on the instance, and a fake Spotify behind it."""
    app = create_app(app_settings(connections=True))
    fake = FakeSpotify()
    app.state.provider_http_factory = fake.client
    stack = Stack(app, fake, [])
    yield stack
    for client in stack.clients:
        await client.aclose()
    await app.state.engine.dispose()


async def _signed_in(stack: Stack, users: list[str]) -> tuple[httpx.AsyncClient, uuid.UUID]:
    client = stack.new_client()
    return client, await sign_up(client, users)


def _query(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


async def _start(client: httpx.AsyncClient, **body: str) -> dict[str, str]:
    r = await client.post("/v1/connections/spotify/start", json=body)
    assert r.status_code == 200, r.text
    return _query(r.json()["authorize_url"])


def _approve(stack: Stack, query: dict[str, str], account: str, name: str) -> str:
    """What the browser carries back from Spotify once the user approves."""
    return stack.fake.issue_code(
        account,
        name,
        challenge=query["code_challenge"],
        redirect_uri=query["redirect_uri"],
    )


async def _connect(
    stack: Stack,
    client: httpx.AsyncClient,
    account: str = "spotify_ada",
    name: str = "Ada",
    **body: str,
) -> httpx.Response:
    query = await _start(client, **body)
    code = _approve(stack, query, account, name)
    return await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )


async def _expire_access_token(session: AsyncSession, connection_id: str) -> None:
    await session.execute(
        text(
            "UPDATE connections SET access_expires_at = now() - interval '1 minute' WHERE id = :id"
        ),
        {"id": connection_id},
    )
    await session.commit()


# --- is it offered ------------------------------------------------------------------


async def test_spotify_is_not_offered_when_the_instance_has_no_spotify_app(
    api: httpx.AsyncClient, users: list[str]
) -> None:
    await sign_up(api, users)
    providers = (await api.get("/v1/connections/providers")).json()
    assert providers == [{"provider": "spotify", "configured": False}]

    r = await api.post("/v1/connections/spotify/start", json={})
    assert r.status_code == 404
    assert r.json()["code"] == "provider_not_configured"


async def test_spotify_is_offered_when_the_instance_has_set_it_up(
    stack: Stack, users: list[str]
) -> None:
    client, _ = await _signed_in(stack, users)
    providers = (await client.get("/v1/connections/providers")).json()
    assert providers == [{"provider": "spotify", "configured": True}]


async def test_an_unknown_provider_is_a_404(stack: Stack, users: list[str]) -> None:
    client, _ = await _signed_in(stack, users)
    r = await client.post("/v1/connections/myspace/start", json={})
    assert r.status_code == 404


async def test_every_route_needs_a_signed_in_user(stack: Stack) -> None:
    anonymous = stack.new_client()
    fake_id = uuid.uuid4()
    for method, path in (
        ("GET", "/v1/connections"),
        ("GET", "/v1/connections/providers"),
        ("POST", "/v1/connections/spotify/start"),
        ("POST", "/v1/connections/spotify/callback"),
        ("POST", f"/v1/connections/{fake_id}/disconnect"),
    ):
        r = await anonymous.request(method, path, json={})
        assert r.status_code == 401, (method, path, r.status_code)


# --- the sign-in -----------------------------------------------------------------------


async def test_the_sign_in_starts_on_spotify_with_our_app_state_and_pkce(
    stack: Stack, users: list[str]
) -> None:
    client, _ = await _signed_in(stack, users)
    r = await client.post("/v1/connections/spotify/start", json={})
    url = urlsplit(r.json()["authorize_url"])
    assert (url.netloc, url.path) == ("accounts.spotify.com", "/authorize")
    query = _query(r.json()["authorize_url"])
    assert query["client_id"] == CLIENT_ID
    assert query["redirect_uri"] == REDIRECT_URI  # the 127.0.0.1 address, exactly
    assert query["response_type"] == "code"
    assert query["code_challenge_method"] == "S256"
    assert query["state"] and query["code_challenge"]
    assert set(query["scope"].split()) == {"user-follow-read", "user-library-read"}


async def test_connecting_stores_the_account_and_shows_no_tokens(
    stack: Stack, users: list[str]
) -> None:
    client, _ = await _signed_in(stack, users)
    r = await _connect(stack, client, account="spotify_ada", name="Ada Listener")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["return_to"] == "/sources"
    connection = body["connection"]
    assert (connection["provider"], connection["display_name"], connection["status"]) == (
        "spotify",
        "Ada Listener",
        "connected",
    )
    assert set(connection["scopes"]) == {"user-follow-read", "user-library-read"}

    listed = (await client.get("/v1/connections")).json()
    assert [c["id"] for c in listed] == [connection["id"]]
    # No token, in any field, of the callback or the list.
    raw = r.text + (await client.get("/v1/connections")).text
    for secret in ("access-", "refresh-", "token", CLIENT_SECRET):
        assert secret not in raw, secret


async def test_the_display_name_falls_back_to_the_account_id(
    stack: Stack, users: list[str]
) -> None:
    client, _ = await _signed_in(stack, users)
    query = await _start(client)
    code = stack.fake.issue_code(
        "anon_account", "", challenge=query["code_challenge"], redirect_uri=query["redirect_uri"]
    )
    stack.fake.names["anon_account"] = ""  # Spotify sends a null display name
    r = await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    assert r.status_code == 200, r.text
    assert r.json()["connection"]["display_name"] == "anon_account"


@pytest.mark.parametrize(
    ("asked", "returned"),
    [
        ("/onboarding", "/onboarding"),
        ("/sources?settings=abc", "/sources?settings=abc"),
        ("https://evil.example/", "/sources"),
        ("//evil.example", "/sources"),
    ],
)
async def test_the_user_is_returned_to_a_page_on_this_site_only(
    stack: Stack, users: list[str], asked: str, returned: str
) -> None:
    client, _ = await _signed_in(stack, users)
    r = await _connect(stack, client, return_to=asked)
    assert r.json()["return_to"] == returned


async def test_tokens_are_stored_encrypted_and_the_state_only_as_a_hash(
    stack: Stack, session: AsyncSession, users: list[str]
) -> None:
    client, user_id = await _signed_in(stack, users)
    query = await _start(client)
    code = _approve(stack, query, "spotify_ada", "Ada")
    await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )

    row = (
        (
            await session.execute(
                text(
                    "SELECT refresh_token_encrypted, access_token_encrypted FROM connections"
                    " WHERE user_id = :u"
                ),
                {"u": user_id},
            )
        )
        .mappings()
        .one()
    )
    refresh, access = stack.fake.tokens_of("spotify_ada")
    for stored, clear in (
        (row["refresh_token_encrypted"], refresh[0]),
        (row["access_token_encrypted"], access[0]),
    ):
        assert clear.encode() not in bytes(stored)  # not in the clear
        assert decrypt_secrets(bytes(stored), key=SECRETS_KEY) == {"token": clear}

    plain = (
        await session.execute(
            text("SELECT count(*) FROM connection_states WHERE state_hash = :s"),
            {"s": query["state"]},
        )
    ).scalar_one()
    assert plain == 0  # the state itself is never stored


async def test_the_callback_keeps_secrets_out_of_the_logs(
    stack: Stack, users: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    client, _ = await _signed_in(stack, users)
    query = await _start(client)
    code = _approve(stack, query, "spotify_ada", "Ada")
    await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    refresh, access = stack.fake.tokens_of("spotify_ada")
    for secret in (CLIENT_SECRET, code, query["state"], refresh[0], access[0]):
        assert secret not in caplog.text


# --- the state -----------------------------------------------------------------------


async def test_a_state_can_be_used_once(stack: Stack, users: list[str]) -> None:
    client, _ = await _signed_in(stack, users)
    query = await _start(client)
    first = _approve(stack, query, "spotify_ada", "Ada")
    assert (
        await client.post(
            "/v1/connections/spotify/callback", json={"code": first, "state": query["state"]}
        )
    ).status_code == 200

    second = _approve(stack, query, "spotify_ada", "Ada")
    r = await client.post(
        "/v1/connections/spotify/callback", json={"code": second, "state": query["state"]}
    )
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_state"


async def test_an_unknown_state_is_refused(stack: Stack, users: list[str]) -> None:
    client, _ = await _signed_in(stack, users)
    r = await client.post(
        "/v1/connections/spotify/callback", json={"code": "x", "state": "never-issued"}
    )
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_state"
    assert (await client.get("/v1/connections")).json() == []


async def test_an_expired_state_is_refused(
    stack: Stack, session: AsyncSession, users: list[str]
) -> None:
    client, _ = await _signed_in(stack, users)
    query = await _start(client)
    await session.execute(
        text("UPDATE connection_states SET expires_at = now() - interval '1 minute'")
    )
    await session.commit()
    code = _approve(stack, query, "spotify_ada", "Ada")
    r = await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_state"


async def test_another_users_sign_in_cannot_be_completed_by_someone_else(
    stack: Stack, users: list[str]
) -> None:
    ada, _ = await _signed_in(stack, users)
    mallory, _ = await _signed_in(stack, users)
    query = await _start(ada)
    code = _approve(stack, query, "spotify_ada", "Ada")

    # Mallory sends Ada's state and code (say, from a link she tricked Ada into).
    stolen = await mallory.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    assert stolen.status_code == 400
    assert stolen.json()["code"] == "invalid_state"
    assert (await mallory.get("/v1/connections")).json() == []

    # Her attempt did not spend Ada's state: Ada can still finish.
    mine = await ada.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    assert mine.status_code == 200, mine.text


async def test_cancelling_on_spotify_connects_nothing_and_spends_the_state(
    stack: Stack, users: list[str]
) -> None:
    client, _ = await _signed_in(stack, users)
    query = await _start(client)
    r = await client.post(
        "/v1/connections/spotify/callback", json={"error": "access_denied", "state": query["state"]}
    )
    assert r.status_code == 400
    assert r.json()["code"] == "connection_refused"
    assert (await client.get("/v1/connections")).json() == []

    code = _approve(stack, query, "spotify_ada", "Ada")
    retry = await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    assert retry.json()["code"] == "invalid_state"


async def test_a_code_spotify_will_not_accept_is_a_refused_sign_in(
    stack: Stack, users: list[str]
) -> None:
    client, _ = await _signed_in(stack, users)
    query = await _start(client)
    # A code issued against a different PKCE challenge: the verifier will not match.
    code = stack.fake.issue_code(
        "spotify_ada", "Ada", challenge="not-this-one", redirect_uri=query["redirect_uri"]
    )
    r = await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    assert r.status_code == 400
    assert r.json()["code"] == "connection_refused"
    assert (await client.get("/v1/connections")).json() == []


async def test_spotify_being_down_connects_nothing(stack: Stack, users: list[str]) -> None:
    client, _ = await _signed_in(stack, users)
    query = await _start(client)
    code = _approve(stack, query, "spotify_ada", "Ada")
    stack.fake.down = True
    r = await client.post(
        "/v1/connections/spotify/callback", json={"code": code, "state": query["state"]}
    )
    assert r.status_code == 502
    assert r.json()["code"] == "provider_unavailable"
    assert (await client.get("/v1/connections")).json() == []


# --- the token the worker will be given ---------------------------------------------------


async def _connected(stack: Stack, users: list[str]) -> tuple[httpx.AsyncClient, uuid.UUID, str]:
    client, user_id = await _signed_in(stack, users)
    r = await _connect(stack, client)
    assert r.status_code == 200, r.text
    return client, user_id, r.json()["connection"]["id"]


async def _token(database: Database, stack: Stack, user_id: uuid.UUID, connection_id: str) -> str:
    async with database.session_factory() as session, stack.fake.client() as http:
        return await access_token(
            session,
            user_id=user_id,
            connection_id=uuid.UUID(connection_id),
            app=APP,
            secrets_key=SECRETS_KEY,
            http=http,
        )


async def test_a_token_that_has_not_expired_is_handed_out_without_asking_spotify(
    stack: Stack, database: Database, users: list[str]
) -> None:
    _, user_id, connection_id = await _connected(stack, users)
    before = stack.fake.token_calls
    token = await _token(database, stack, user_id, connection_id)
    assert token in stack.fake.tokens_of("spotify_ada")[1]
    assert stack.fake.token_calls == before


async def test_an_expired_token_is_refreshed_and_the_new_one_stored(
    stack: Stack, database: Database, session: AsyncSession, users: list[str]
) -> None:
    _, user_id, connection_id = await _connected(stack, users)
    await _expire_access_token(session, connection_id)

    token = await _token(database, stack, user_id, connection_id)
    assert stack.fake.refresh_calls == 1
    assert token == stack.fake.tokens_of("spotify_ada")[1][-1]  # the newest one

    # It is stored, so the next call needs no refresh.
    assert await _token(database, stack, user_id, connection_id) == token
    assert stack.fake.refresh_calls == 1


async def test_a_rotated_refresh_token_replaces_the_stored_one(
    stack: Stack, database: Database, session: AsyncSession, users: list[str]
) -> None:
    stack.fake.rotate_refresh = True
    _, user_id, connection_id = await _connected(stack, users)
    await _expire_access_token(session, connection_id)
    await _token(database, stack, user_id, connection_id)

    stored = (
        await session.execute(
            text("SELECT refresh_token_encrypted FROM connections WHERE id = :id"),
            {"id": connection_id},
        )
    ).scalar_one()
    assert (
        decrypt_secrets(bytes(stored), key=SECRETS_KEY)["token"]
        == stack.fake.tokens_of("spotify_ada")[0][-1]
    )


async def test_two_fetches_at_once_refresh_the_token_once(
    stack: Stack, database: Database, session: AsyncSession, users: list[str]
) -> None:
    _, user_id, connection_id = await _connected(stack, users)
    await _expire_access_token(session, connection_id)

    tokens = await asyncio.gather(
        *(_token(database, stack, user_id, connection_id) for _ in range(5))
    )
    assert stack.fake.refresh_calls == 1  # the row lock made the others wait, then read
    assert len(set(tokens)) == 1


async def test_a_revoked_connection_must_be_connected_again(
    stack: Stack, database: Database, session: AsyncSession, users: list[str]
) -> None:
    client, user_id, connection_id = await _connected(stack, users)
    await _expire_access_token(session, connection_id)
    stack.fake.revoke_account("spotify_ada")  # the user removed the app at spotify.com

    with pytest.raises(NeedsReconnectError):
        await _token(database, stack, user_id, connection_id)

    # It is recorded, and the tokens are gone.
    assert (await client.get("/v1/connections")).json()[0]["status"] == "needs_reconnect"
    row = (
        (
            await session.execute(
                text(
                    "SELECT refresh_token_encrypted, access_token_encrypted FROM connections"
                    " WHERE id = :id"
                ),
                {"id": connection_id},
            )
        )
        .mappings()
        .one()
    )
    assert (row["refresh_token_encrypted"], row["access_token_encrypted"]) == (None, None)
    # Asking again does not call Spotify.
    calls = stack.fake.token_calls
    with pytest.raises(NeedsReconnectError):
        await _token(database, stack, user_id, connection_id)
    assert stack.fake.token_calls == calls


async def test_spotify_being_down_does_not_disconnect_anyone(
    stack: Stack, database: Database, session: AsyncSession, users: list[str]
) -> None:
    client, user_id, connection_id = await _connected(stack, users)
    await _expire_access_token(session, connection_id)
    stack.fake.down = True

    with pytest.raises(ProviderUnavailableError):
        await _token(database, stack, user_id, connection_id)

    assert (await client.get("/v1/connections")).json()[0]["status"] == "connected"
    stack.fake.down = False
    assert await _token(database, stack, user_id, connection_id)  # and it works again


async def test_another_users_connection_gives_no_token(
    stack: Stack, database: Database, users: list[str]
) -> None:
    _, _, connection_id = await _connected(stack, users)
    _, mallory_id = await _signed_in(stack, users)
    from app.repositories.errors import NotFoundError

    with pytest.raises(NotFoundError):
        await _token(database, stack, mallory_id, connection_id)


# --- disconnecting and reconnecting ---------------------------------------------------------


async def test_disconnecting_forgets_the_tokens_and_keeps_the_connection(
    stack: Stack, session: AsyncSession, users: list[str]
) -> None:
    client, _, connection_id = await _connected(stack, users)
    r = await client.post(f"/v1/connections/{connection_id}/disconnect")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "needs_reconnect"

    row = (
        await session.execute(
            text(
                "SELECT refresh_token_encrypted, access_token_encrypted, access_expires_at"
                " FROM connections WHERE id = :id"
            ),
            {"id": connection_id},
        )
    ).one()
    assert tuple(row) == (None, None, None)
    assert [c["id"] for c in (await client.get("/v1/connections")).json()] == [connection_id]


async def test_connecting_the_same_account_again_brings_the_connection_back(
    stack: Stack, users: list[str]
) -> None:
    client, _, connection_id = await _connected(stack, users)
    await client.post(f"/v1/connections/{connection_id}/disconnect")

    again = await _connect(stack, client, account="spotify_ada", name="Ada Renamed")
    assert again.status_code == 200, again.text
    connection = again.json()["connection"]
    assert connection["id"] == connection_id  # the same row: sources that point at it work again
    assert (connection["status"], connection["display_name"]) == ("connected", "Ada Renamed")
    assert len((await client.get("/v1/connections")).json()) == 1


async def test_a_different_spotify_account_is_a_separate_connection(
    stack: Stack, users: list[str]
) -> None:
    client, _, first = await _connected(stack, users)
    other = await _connect(stack, client, account="spotify_grace", name="Grace")
    assert other.json()["connection"]["id"] != first
    assert len((await client.get("/v1/connections")).json()) == 2


# --- whose it is -------------------------------------------------------------------------------


async def test_a_connection_belongs_to_one_user(stack: Stack, users: list[str]) -> None:
    ada, _, connection_id = await _connected(stack, users)
    mallory, _ = await _signed_in(stack, users)

    assert (await mallory.get("/v1/connections")).json() == []
    r = await mallory.post(f"/v1/connections/{connection_id}/disconnect")
    assert r.status_code == 404  # not found, not forbidden
    assert (await ada.get("/v1/connections")).json()[0]["status"] == "connected"


async def test_the_same_spotify_account_can_be_connected_by_two_users(
    stack: Stack, users: list[str]
) -> None:
    _ada, _, first = await _connected(stack, users)
    grace, _ = await _signed_in(stack, users)
    r = await _connect(stack, grace, account="spotify_ada", name="Ada")
    assert r.status_code == 200, r.text
    assert r.json()["connection"]["id"] != first


async def test_deleting_an_account_deletes_its_connections(
    stack: Stack, session: AsyncSession, users: list[str]
) -> None:
    client, user_id, _ = await _connected(stack, users)
    await _start(client)  # leaves a pending sign-in too

    await session.execute(text("DELETE FROM sessions WHERE user_id = :u"), {"u": user_id})
    await session.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})
    await session.commit()

    for table in ("connections", "connection_states"):
        count = (
            await session.execute(
                text(f"SELECT count(*) FROM {table} WHERE user_id = :u"),  # noqa: S608
                {"u": user_id},
            )
        ).scalar_one()
        assert count == 0, table


async def test_a_started_sign_in_is_swept_when_the_next_one_starts(
    stack: Stack, session: AsyncSession, users: list[str]
) -> None:
    client, user_id = await _signed_in(stack, users)
    await _start(client)
    await session.execute(
        text("UPDATE connection_states SET expires_at = :past WHERE user_id = :u"),
        {"past": dt.datetime.now(dt.UTC) - dt.timedelta(days=1), "u": user_id},
    )
    await session.commit()
    await _start(client)
    remaining = (
        await session.execute(
            text("SELECT count(*) FROM connection_states WHERE user_id = :u"), {"u": user_id}
        )
    ).scalar_one()
    assert remaining == 1  # the expired one is gone, the new one is there
