"""The stored instance app against a real Postgres (ADR-0128).

Marked `slow`: `ON CONFLICT`, `bytea` and a real `SECRETS_KEY` are what is under
test, so SQLite would prove nothing.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.source_secrets import SecretsUnreadableError
from app.repositories import instance_secrets
from app.services import instance_app

pytestmark = pytest.mark.slow

KEY = "instance-app-test-key-that-is-long-enough-for-sha256"
CLIENT_ID = "client-id-under-test"
CLIENT_SECRET = "client-secret-under-test"
BASE_URL = "http://127.0.0.1:5173"


def _settings(*, secrets_key: str = KEY, env: bool = False) -> Settings:
    """Settings isolated from the developer's `.env` (conftest's reason)."""
    return Settings(
        database_url="postgresql://user:pass@dead.invalid/unused",
        secrets_key=secrets_key,
        spotify_client_id="env-client-id" if env else None,
        spotify_client_secret="env-client-secret" if env else None,
        public_base_url="http://env.example.com" if env else None,
    )


@pytest.fixture(autouse=True)
async def _no_stored_row(session: AsyncSession) -> AsyncIterator[None]:
    await instance_secrets.delete_secret(session, instance_app.SECRET_NAME)
    await session.commit()
    yield
    await instance_secrets.delete_secret(session, instance_app.SECRET_NAME)
    await session.commit()


async def test_a_stored_app_is_read_back_and_holds_no_plaintext(session: AsyncSession) -> None:
    settings = _settings()
    await instance_app.save(
        session,
        actor_id=None,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        public_base_url=BASE_URL,
        settings=settings,
    )
    await session.commit()

    stored = await instance_app.load(session, settings)
    assert stored == instance_app.InstanceApp(CLIENT_ID, CLIENT_SECRET, BASE_URL)
    assert stored.configured

    row = await session.execute(
        text("SELECT payload FROM instance_secrets WHERE name = :n"),
        {"n": instance_app.SECRET_NAME},
    )
    ciphertext = bytes(row.scalar_one())
    for plaintext in (CLIENT_SECRET, CLIENT_ID):
        assert plaintext.encode() not in ciphertext, "a secret is in the row, unencrypted"


async def test_with_no_row_the_environment_decides(session: AsyncSession) -> None:
    app = await instance_app.load(session, _settings(env=True))
    assert app.client_id == "env-client-id"
    assert app.public_base_url == "http://env.example.com"
    assert app.configured


async def test_the_stored_row_wins_over_the_environment(session: AsyncSession) -> None:
    settings = _settings(env=True)
    await instance_app.save(
        session,
        actor_id=None,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        public_base_url=BASE_URL,
        settings=settings,
    )
    await session.commit()

    app = await instance_app.load(session, settings)
    assert app.client_id == CLIENT_ID
    assert app.public_base_url == BASE_URL


async def test_saving_twice_replaces_the_row(session: AsyncSession) -> None:
    settings = _settings()
    for secret in ("first-secret", "second-secret"):
        await instance_app.save(
            session,
            actor_id=None,
            client_id=CLIENT_ID,
            client_secret=secret,
            public_base_url=BASE_URL,
            settings=settings,
        )
    await session.commit()

    assert await instance_secrets.list_names(session) == [instance_app.SECRET_NAME]
    assert (await instance_app.load(session, settings)).client_secret == "second-secret"


async def test_clearing_hands_the_decision_back_to_the_environment(session: AsyncSession) -> None:
    settings = _settings(env=True)
    await instance_app.save(
        session,
        actor_id=None,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        public_base_url=BASE_URL,
        settings=settings,
    )
    await session.commit()

    assert await instance_app.clear(session) is True
    await session.commit()
    assert await instance_app.clear(session) is False
    assert (await instance_app.load(session, settings)).client_id == "env-client-id"


async def test_a_rotated_key_is_an_error_not_a_fallback(session: AsyncSession) -> None:
    """Silently falling back would downgrade a deployment to weaker configuration."""
    settings = _settings()
    await instance_app.save(
        session,
        actor_id=None,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        public_base_url=BASE_URL,
        settings=settings,
    )
    await session.commit()

    rotated = _settings(secrets_key=KEY + "-rotated", env=True)
    with pytest.raises(SecretsUnreadableError):
        await instance_app.load(session, rotated)


async def test_a_missing_part_is_refused_before_it_is_stored(session: AsyncSession) -> None:
    settings = _settings()
    with pytest.raises(instance_app.InvalidInstanceAppError):
        await instance_app.save(
            session,
            actor_id=None,
            client_id=CLIENT_ID,
            client_secret="",
            public_base_url=BASE_URL,
            settings=settings,
        )
    assert await instance_app.load_stored(session, settings) is None
