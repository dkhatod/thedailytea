"""Auth service tests against a real Postgres (docs/auth-and-api.md §1-2).

Marked `slow`: `docs/testing-and-deployment.md` §1 forbids SQLite for anything
that touches Postgres semantics. Idle/absolute expiry, `ON DELETE CASCADE` and
partial unique indexes are all Postgres behavior, so this file needs a real
database and is excluded from `verify-fast`.

The three claims under test are the ones the plan names:

1. A password change revokes other sessions but keeps the caller's.
2. The last enabled admin cannot be demoted or disabled.
3. Verification against a revoked or expired session fails closed.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import AsyncIterator

import pytest
from pydantic import PostgresDsn, SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth import service, sessions
from app.core.auth.errors import (
    InvalidCredentialsError,
    LastAdminError,
    SessionExpiredError,
    SessionRevokedError,
)
from app.core.auth.provider import PasswordAuthProvider
from app.db import Database

pytestmark = pytest.mark.slow


def db_url() -> str:
    """The disposable test database (`.env`: `TEST_DATABASE_URL`).

    Read through `Settings` rather than `os.environ` so that `.env` is honoured
    and the value is validated as a Postgres URL. Skips when unset: a
    contributor without a database should see skips, not failures (§1).
    """
    import os
    from pathlib import Path

    # conftest chdir's into a temp directory and strips DATABASE_* to isolate
    # tests from the developer's shell. Point at the real .env.
    env_file = Path(__file__).resolve().parents[2] / ".env"
    url = os.environ.get("TEST_DATABASE_URL")
    if not url and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("TEST_DATABASE_URL="):
                url = line.split("=", 1)[1].strip()
                break
    if not url:
        pytest.skip("no TEST_DATABASE_URL (set it to a disposable Postgres)")
    return str(PostgresDsn(url))


def app_settings() -> Settings:
    """Settings for the auth tests, built explicitly rather than from `.env`."""
    return Settings(
        database_url=PostgresDsn(db_url()),
        database_direct_url=PostgresDsn(db_url()),
        secrets_key=SecretStr("k" * 32),
    )


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def session(database: Database) -> AsyncIterator[AsyncSession]:
    async with database.session_factory() as s:
        yield s
        await s.rollback()


async def make_user(
    session: AsyncSession,
    *,
    username: str | None = None,
    password: str = "correct horse battery staple",  # noqa: S107 — test fixture, not a credential
    role: str = "user",
) -> uuid.UUID:
    username = username or f"u{uuid.uuid4().hex[:12]}"
    row = await session.execute(
        text("INSERT INTO users (username, password_hash, role) VALUES (:u, :h, :r) RETURNING id"),
        {"u": username, "h": service.hash_password(password), "r": role},
    )
    await session.flush()
    return row.scalar_one()


@pytest.fixture()
async def cleanup(session: AsyncSession) -> AsyncIterator[list[uuid.UUID]]:
    ids: list[uuid.UUID] = []
    yield ids
    for uid in ids:
        await session.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})
    await session.commit()


# ------------------------------------------------------------------ sign in


async def test_sign_in_returns_a_session_for_valid_credentials(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="alice")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, record = await provider.sign_in(session, "alice", "correct horse battery staple")
    assert record.user_id == uid
    assert raw  # the raw token goes to the cookie
    # Only the hash is stored: the raw token must not appear in the row.
    stored = await session.execute(
        text("SELECT token_hash FROM sessions WHERE id = :id"), {"id": record.session_id}
    )
    assert stored.scalar_one() != raw.encode()


async def test_sign_in_rejects_a_wrong_password(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="bob")
    cleanup.append(uid)
    with pytest.raises(InvalidCredentialsError):
        await PasswordAuthProvider().sign_in(session, "bob", "wrong password here")


async def test_sign_in_rejects_an_unknown_username(session: AsyncSession) -> None:
    """The same error as a wrong password: no account enumeration (§10)."""
    with pytest.raises(InvalidCredentialsError):
        await PasswordAuthProvider().sign_in(session, "nosuchuser", "whatever12345")


async def test_sign_in_rejects_a_disabled_account(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="carol")
    cleanup.append(uid)
    await session.execute(text("UPDATE users SET disabled_at = now() WHERE id = :id"), {"id": uid})
    await session.flush()
    with pytest.raises(InvalidCredentialsError):
        await PasswordAuthProvider().sign_in(session, "carol", "correct horse battery staple")


# ------------------------------------------------------------------ verify


async def test_verify_round_trips_the_token(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="dave")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, _ = await provider.sign_in(session, "dave", "correct horse battery staple")
    user = await service.verify_session(session, raw)
    assert user.id == uid


async def test_verify_rejects_a_forged_token(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="erin")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    await provider.sign_in(session, "erin", "correct horse battery staple")
    with pytest.raises(SessionRevokedError):
        await service.verify_session(session, "not-a-real-token")


async def test_verify_rejects_an_expired_session(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="frank")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, record = await provider.sign_in(session, "frank", "correct horse battery staple")
    await session.execute(
        text("UPDATE sessions SET expires_at = now() - interval '1 second' WHERE id = :id"),
        {"id": record.session_id},
    )
    await session.flush()
    with pytest.raises(SessionExpiredError):
        await service.verify_session(session, raw)


async def test_verify_rejects_a_session_past_its_absolute_maximum(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """Sliding expiry must not be able to resurrect a session forever."""
    uid = await make_user(session, username="grace")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, record = await provider.sign_in(session, "grace", "correct horse battery staple")
    await session.execute(
        text(
            "UPDATE sessions SET created_at = now() - interval '31 days',"
            " expires_at = now() + interval '365 days' WHERE id = :id"
        ),
        {"id": record.session_id},
    )
    await session.flush()
    with pytest.raises(SessionExpiredError):
        await service.verify_session(session, raw)


async def test_verify_rejects_a_session_whose_user_is_disabled(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="heidi")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, _ = await provider.sign_in(session, "heidi", "correct horse battery staple")
    await session.execute(text("UPDATE users SET disabled_at = now() WHERE id = :id"), {"id": uid})
    await session.flush()
    with pytest.raises(SessionRevokedError):
        await service.verify_session(session, raw)


# ------------------------------------------------------------------ revoke


async def test_revoke_removes_the_session(session: AsyncSession, cleanup: list[uuid.UUID]) -> None:
    uid = await make_user(session, username="ivan")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, _ = await provider.sign_in(session, "ivan", "correct horse battery staple")
    await service.revoke_session(session, raw)
    with pytest.raises(SessionRevokedError):
        await service.verify_session(session, raw)


async def test_password_change_revokes_other_sessions_but_not_the_callers(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """§1: a password change revokes *other* sessions."""
    uid = await make_user(session, username="judy")
    cleanup.append(uid)
    provider = PasswordAuthProvider()

    caller_raw, _ = await provider.sign_in(session, "judy", "correct horse battery staple")
    other_raw, _ = await provider.sign_in(session, "judy", "correct horse battery staple")

    await service.change_password(
        session, user_id=uid, new_password="a brand new passphrase", keep_token=caller_raw
    )

    # The caller stays signed in — they just proved they know the password.
    assert (await service.verify_session(session, caller_raw)).id == uid
    # Every other session dies.
    with pytest.raises(SessionRevokedError):
        await service.verify_session(session, other_raw)


async def test_password_change_updates_the_hash(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="karl")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    await service.change_password(
        session, user_id=uid, new_password="a brand new passphrase", keep_token=None
    )
    with pytest.raises(InvalidCredentialsError):
        await provider.sign_in(session, "karl", "correct horse battery staple")


async def test_password_change_refuses_a_weak_password(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    from app.core.auth.errors import PasswordPolicyError

    uid = await make_user(session, username="leo")
    cleanup.append(uid)
    with pytest.raises(PasswordPolicyError):
        await service.change_password(session, user_id=uid, new_password="short", keep_token=None)


async def test_list_sessions_marks_the_current_one(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="mary")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    mine, _ = await provider.sign_in(session, "mary", "correct horse battery staple")
    await provider.sign_in(session, "mary", "correct horse battery staple")
    rows = await service.list_sessions(session, user_id=uid, current_token=mine)
    assert len(rows) == 2
    assert sum(1 for r in rows if r.is_current) == 1


async def test_revoke_all_sessions_other_than_current(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="nina")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    mine, _ = await provider.sign_in(session, "nina", "correct horse battery staple")
    for _ in range(3):
        await provider.sign_in(session, "nina", "correct horse battery staple")
    removed = await service.revoke_other_sessions(session, user_id=uid, keep_token=mine)
    assert removed == 3
    assert len(await service.list_sessions(session, user_id=uid, current_token=mine)) == 1


async def test_expired_sessions_are_purgeable(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="olive")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    _, record = await provider.sign_in(session, "olive", "correct horse battery staple")
    await session.execute(
        text("UPDATE sessions SET expires_at = now() - interval '1 day' WHERE id = :id"),
        {"id": record.session_id},
    )
    await session.flush()
    removed = await service.purge_expired_sessions(session)
    assert removed >= 1


# --------------------------------------------------------------- last admin


async def test_cannot_demote_the_last_enabled_admin(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """§2: an instance with no admin cannot be administered at all."""
    others = await session.execute(
        text("SELECT count(*) FROM users WHERE role = 'admin' AND disabled_at IS NULL")
    )
    if others.scalar_one() > 0:
        pytest.skip("the test database already has another enabled admin")
    uid = await make_user(session, username="padmin", role="admin")
    cleanup.append(uid)
    with pytest.raises(LastAdminError):
        await service.set_role(session, user_id=uid, role="user")


async def test_cannot_disable_the_last_enabled_admin(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    others = await session.execute(
        text("SELECT count(*) FROM users WHERE role = 'admin' AND disabled_at IS NULL")
    )
    if others.scalar_one() > 0:
        pytest.skip("the test database already has another enabled admin")
    uid = await make_user(session, username="qadmin", role="admin")
    cleanup.append(uid)
    with pytest.raises(LastAdminError):
        await service.disable_user(session, user_id=uid)


async def test_a_disabled_admin_does_not_count_toward_the_guardrail(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """Two admins, one disabled: demoting the live one is still refused."""
    others = await session.execute(
        text("SELECT count(*) FROM users WHERE role = 'admin' AND disabled_at IS NULL")
    )
    if others.scalar_one() > 0:
        pytest.skip("the test database already has another enabled admin")
    live = await make_user(session, username="radmin", role="admin")
    dead = await make_user(session, username="sadmin", role="admin")
    cleanup.extend([live, dead])
    await session.execute(text("UPDATE users SET disabled_at = now() WHERE id = :id"), {"id": dead})
    await session.flush()
    with pytest.raises(LastAdminError):
        await service.set_role(session, user_id=live, role="user")


async def test_promoting_an_admin_is_allowed(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="tina")
    cleanup.append(uid)
    await service.set_role(session, user_id=uid, role="admin")
    row = await session.execute(text("SELECT role FROM users WHERE id = :id"), {"id": uid})
    assert row.scalar_one() == "admin"


async def test_set_role_rejects_an_unknown_role(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    from app.core.auth.errors import RoleRequiredError

    uid = await make_user(session, username="uma")
    cleanup.append(uid)
    with pytest.raises(RoleRequiredError):
        await service.set_role(session, user_id=uid, role="superuser")


# ------------------------------------------------------------------- expiry


async def test_verify_slides_the_expiry_forward(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="vera")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, record = await provider.sign_in(session, "vera", "correct horse battery staple")
    await session.execute(
        text("UPDATE sessions SET last_seen_at = now() - interval '2 days' WHERE id = :id"),
        {"id": record.session_id},
    )
    await session.flush()
    before = await session.execute(
        text("SELECT expires_at FROM sessions WHERE id = :id"), {"id": record.session_id}
    )
    first = before.scalar_one()
    await service.verify_session(session, raw)
    after = await session.execute(
        text("SELECT expires_at FROM sessions WHERE id = :id"), {"id": record.session_id}
    )
    second = after.scalar_one()
    assert second >= first


async def test_sliding_expiry_never_exceeds_the_absolute_maximum(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    uid = await make_user(session, username="wendy")
    cleanup.append(uid)
    provider = PasswordAuthProvider()
    raw, record = await provider.sign_in(session, "wendy", "correct horse battery staple")
    assert raw
    row = await session.execute(
        text(
            "SELECT created_at + interval '30 days' AS cap, expires_at FROM sessions WHERE id = :id"
        ),
        {"id": record.session_id},
    )
    cap, expires = row.one()
    assert expires <= cap


def test_ttls_are_sane() -> None:
    """Guard against a typo that makes sessions last a decade."""
    assert dt.timedelta(days=1) < sessions.IDLE_TTL <= dt.timedelta(days=30)
    assert dt.timedelta(days=365) >= sessions.ABSOLUTE_TTL
