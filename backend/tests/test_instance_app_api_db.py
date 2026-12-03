"""The in-app writer for the instance's app credential (ADR-0128, slow: real DB).

What matters here is not the storage (proved in `test_instance_app_db.py`) but
the gate: a reader may see whether Connect is offered, only an admin may set or
clear the app, and no response ever carries the secret.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.core.auth.service import AuthenticatedUser
from app.services import instance_app
from tests.connect_support import Stack
from tests.support import make_user

pytestmark = pytest.mark.slow

SECRET = "api-test-client-secret"
CLIENT_ID = "api-test-client-id-0123456789"
BASE_URL = "http://127.0.0.1:5173"


async def _as(app: FastAPI, session: AsyncSession, role: str) -> uuid.UUID:
    """Answer every request as a real account with `role`.

    The account is in `users` because `instance_secrets.updated_by` is a foreign
    key: the row must name who wrote it, and a fabricated id would be a lie the
    schema refuses (ADR-0128).
    """
    user_id = await make_user(session, username=f"probe_{uuid.uuid4().hex[:10]}", role=role)
    await session.commit()

    async def _user() -> AuthenticatedUser:
        return AuthenticatedUser(id=user_id, username="probe", role=role)

    app.dependency_overrides[current_user] = _user
    return user_id


@pytest.fixture(autouse=True)
async def _no_stored_app(session: AsyncSession) -> AsyncIterator[None]:
    await instance_app.clear(session)
    await session.commit()
    yield
    await instance_app.clear(session)
    await session.execute(text("DELETE FROM users WHERE username LIKE 'probe\\_%'"))
    await session.commit()


async def test_a_reader_may_see_that_connect_is_offered(
    stack: Stack, session: AsyncSession
) -> None:
    await _as(stack.app, session, "user")
    client = stack.new_client()

    # The stack's settings carry the environment form, so Connect is offered
    # before anything is stored; the reader still may not change it.
    first = (await client.get("/v1/connections/providers")).json()[0]
    assert first["source"] == "environment"
    assert first["can_manage"] is False

    await instance_app.save(
        session,
        actor_id=None,
        client_id=CLIENT_ID,
        client_secret=SECRET,
        public_base_url=BASE_URL,
        settings=stack.app.state.settings,
    )
    await session.commit()

    second = await client.get("/v1/connections/providers")
    card = second.json()[0]
    assert card["configured"] is True
    assert card["source"] == "database"
    assert card["can_manage"] is False, "a reader cannot manage the instance"
    assert SECRET not in second.text
    assert CLIENT_ID not in second.text, "the id is shown masked"
    assert card["redirect_uri"] == f"{BASE_URL}/connect/spotify/callback"


async def test_only_an_admin_may_store_the_app(stack: Stack, session: AsyncSession) -> None:
    await _as(stack.app, session, "user")
    client = stack.new_client()
    refused = await client.put(
        "/v1/instance/connected-app",
        json={"client_id": CLIENT_ID, "client_secret": SECRET, "public_base_url": BASE_URL},
    )
    assert refused.status_code == 403
    assert refused.json()["code"] == "role_required"

    await _as(stack.app, session, "admin")
    stored = await client.put(
        "/v1/instance/connected-app",
        json={"client_id": CLIENT_ID, "client_secret": SECRET, "public_base_url": BASE_URL},
    )
    assert stored.status_code == 204, stored.text

    # The one read the card makes: offered, stored on the instance, and this
    # caller may manage it. No secret anywhere in the answer.
    providers = await client.get("/v1/connections/providers")
    card = providers.json()[0]
    assert card["configured"] is True
    assert card["source"] == "database"
    assert card["can_manage"] is True
    assert SECRET not in providers.text
    assert CLIENT_ID not in providers.text


async def test_a_bad_address_is_refused_before_anything_is_stored(
    stack: Stack, session: AsyncSession
) -> None:
    await _as(stack.app, session, "admin")
    client = stack.new_client()

    bad = await client.put(
        "/v1/instance/connected-app",
        json={
            "client_id": CLIENT_ID,
            "client_secret": SECRET,
            "public_base_url": f"{BASE_URL}/a/path",
        },
    )
    assert bad.status_code == 422
    assert bad.json()["code"] == "invalid_instance_app"
    assert await instance_app.load_stored(session, stack.app.state.settings) is None


async def test_clearing_is_an_admin_act_and_restores_the_fallback(
    stack: Stack, session: AsyncSession
) -> None:
    await _as(stack.app, session, "admin")
    client = stack.new_client()
    await client.put(
        "/v1/instance/connected-app",
        json={"client_id": CLIENT_ID, "client_secret": SECRET, "public_base_url": BASE_URL},
    )

    await _as(stack.app, session, "user")
    assert (await client.delete("/v1/instance/connected-app")).status_code == 403

    await _as(stack.app, session, "admin")
    assert (await client.delete("/v1/instance/connected-app")).status_code == 204
    after = (await client.get("/v1/connections/providers")).json()[0]
    assert after["configured"] is True, "the test settings set the environment form"
    assert after["source"] == "environment"


async def test_the_stored_secret_is_ciphertext(stack: Stack, session: AsyncSession) -> None:
    await _as(stack.app, session, "admin")
    client = stack.new_client()
    await client.put(
        "/v1/instance/connected-app",
        json={"client_id": CLIENT_ID, "client_secret": SECRET, "public_base_url": BASE_URL},
    )

    row = await session.execute(text("SELECT payload FROM instance_secrets"))
    ciphertext = bytes(row.scalar_one())
    assert SECRET.encode() not in ciphertext
    assert CLIENT_ID.encode() not in ciphertext
