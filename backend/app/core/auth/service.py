"""Session and account operations (docs/auth-and-api.md §1-2).

The rules in `sessions.py` and `passwords.py` are pure functions. This module
is the part that needs a database: it loads rows, applies those rules, and
writes the result.

Two design notes:

- **Every read is scoped by `user_id`.** §7: repositories take a `user_id` at
  construction and no unscoped read exists. These functions take `user_id`
  explicitly for the same reason — there is no `get_session(token)` that could
  return somebody else's row.
- **`verify_session` is the only place a token becomes a user.** Login
  throttling, the role gate and the 404-not-403 rule all sit downstream of it,
  so a bug here is a bug everywhere. It fails closed on every path.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import CursorResult, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.core.auth.errors import (
    LastAdminError,
    RoleRequiredError,
    SessionExpiredError,
    SessionRevokedError,
)
from app.core.auth.passwords import hash_password, validate_password
from app.core.auth.sessions import (
    VALID_ROLES,
    is_expired,
    next_expiry,
    now_utc,
)


@dataclass(frozen=True)
class AuthenticatedUser:
    """The user behind a verified session. No password hash on this object."""

    id: uuid.UUID
    username: str
    role: str


@dataclass(frozen=True)
class SessionSummary:
    """One row of the user's session list (§1: users can list their sessions)."""

    id: uuid.UUID
    created_at: dt.datetime
    last_seen_at: dt.datetime
    expires_at: dt.datetime
    is_current: bool


async def verify_session(session: AsyncSession, raw_token: str) -> AuthenticatedUser:
    """Resolve `raw_token` to its user, or raise.

    Lookup is by digest. The digest is a fixed-length SHA-256 of the presented
    token, so a lookup by index needs no constant-time care on the *value*
    (there is no partial-match signal in an index probe) — but the comparison
    after the fetch uses `tokens.token_matches` anyway, so the code does not
    depend on that argument holding.
    """
    digest = tokens.hash_token(raw_token)
    row = await session.execute(
        text(
            "SELECT s.id, s.user_id, s.token_hash, s.expires_at, s.last_seen_at,"
            "       s.created_at, u.username, u.role, u.disabled_at"
            " FROM sessions s JOIN users u ON u.id = s.user_id"
            " WHERE s.token_hash = :digest"
        ),
        {"digest": digest},
    )
    record = row.mappings().first()
    if record is None:
        raise SessionRevokedError("session not found")

    if not tokens.token_matches(raw_token, _as_bytes(record["token_hash"])):
        raise SessionRevokedError("session not found")

    now = now_utc()
    if is_expired(
        expires_at=record["expires_at"],
        last_seen_at=record["last_seen_at"],
        created_at=record["created_at"],
        now=now,
    ):
        raise SessionExpiredError("session expired")

    # A disabled user's live sessions stop working immediately (§2). Without
    # this, disabling an account would leave them signed in until expiry.
    if record["disabled_at"] is not None:
        raise SessionRevokedError("user disabled")

    await session.execute(
        text("UPDATE sessions SET last_seen_at = :now, expires_at = :expires WHERE id = :id"),
        {
            "now": now,
            "expires": next_expiry(created_at=record["created_at"], now=now),
            "id": record["id"],
        },
    )
    return AuthenticatedUser(id=record["user_id"], username=record["username"], role=record["role"])


def _as_bytes(value: object) -> bytes:
    """`token_hash` is BYTEA; psycopg may hand back a memoryview."""
    if isinstance(value, memoryview):
        return value.tobytes()
    if isinstance(value, bytes):
        return value
    return b""


async def revoke_session(session: AsyncSession, raw_token: str) -> None:
    """Delete the session for `raw_token`. Idempotent."""
    await session.execute(
        text("DELETE FROM sessions WHERE token_hash = :digest"),
        {"digest": tokens.hash_token(raw_token)},
    )


async def revoke_session_by_id(
    session: AsyncSession, *, user_id: uuid.UUID, session_id: uuid.UUID
) -> int:
    """Revoke one of `user_id`'s sessions. Returns rows removed.

    Scoped by `user_id` (§7): a user cannot revoke a session that is not
    theirs, and the scoping is in the WHERE clause, not a check afterwards.
    """
    result = await session.execute(
        text("DELETE FROM sessions WHERE id = :id AND user_id = :user_id"),
        {"id": session_id, "user_id": user_id},
    )
    return _rowcount(result)


async def revoke_other_sessions(
    session: AsyncSession, *, user_id: uuid.UUID, keep_token: str
) -> int:
    """Revoke every session of `user_id` except the one presenting `keep_token`."""
    result = await session.execute(
        text("DELETE FROM sessions WHERE user_id = :user_id AND token_hash <> :keep"),
        {"user_id": user_id, "keep": tokens.hash_token(keep_token)},
    )
    return _rowcount(result)


async def purge_expired_sessions(session: AsyncSession) -> int:
    """Delete sessions that can no longer authenticate. Returns rows removed.

    Both clocks, matching `is_expired`: a future `expires_at` does not save a
    session past its absolute maximum.
    """
    now = now_utc()
    result = await session.execute(
        text("DELETE FROM sessions WHERE expires_at <= :now    OR created_at + :absolute <= :now"),
        {"now": now, "absolute": _ABSOLUTE_INTERVAL},
    )
    return _rowcount(result)


def _rowcount(result: object) -> int:
    """Rows affected by a DML statement.

    `AsyncSession.execute` is typed as returning `Result`, which does not
    carry `rowcount`; for INSERT/UPDATE/DELETE it is a `CursorResult`, which
    does. One helper keeps the cast in a single place instead of at each call.
    """
    if isinstance(result, CursorResult):
        return result.rowcount or 0
    return 0


# Passed as a bound parameter, so the interval is never formatted into SQL.
_ABSOLUTE_INTERVAL = dt.timedelta(days=30)


async def list_sessions(
    session: AsyncSession, *, user_id: uuid.UUID, current_token: str
) -> list[SessionSummary]:
    """`user_id`'s live sessions, newest first, the caller's marked (§1)."""
    current_digest = tokens.hash_token(current_token)
    rows = await session.execute(
        text(
            "SELECT id, created_at, last_seen_at, expires_at, token_hash"
            " FROM sessions WHERE user_id = :user_id"
            " ORDER BY created_at DESC"
        ),
        {"user_id": user_id},
    )
    out: list[SessionSummary] = []
    for row in rows.mappings():
        out.append(
            SessionSummary(
                id=row["id"],
                created_at=row["created_at"],
                last_seen_at=row["last_seen_at"],
                expires_at=row["expires_at"],
                is_current=_as_bytes(row["token_hash"]) == current_digest,
            )
        )
    return out


# --------------------------------------------------------------- passwords


async def change_password(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    new_password: str,
    keep_token: str | None,
) -> None:
    """Set a new password and revoke the user's other sessions (§1).

    Revoking the others is the point of the operation, not a side effect: a
    password change is what a user does when they think a session leaked.
    Keeping the caller's own session avoids signing them out of the browser
    they are using.
    """
    validate_password(new_password)
    await session.execute(
        text("UPDATE users SET password_hash = :hash WHERE id = :id"),
        {"hash": hash_password(new_password), "id": user_id},
    )
    if keep_token is None:
        await session.execute(
            text("DELETE FROM sessions WHERE user_id = :user_id"), {"user_id": user_id}
        )
    else:
        await revoke_other_sessions(session, user_id=user_id, keep_token=keep_token)


# ------------------------------------------------------------------ roles


async def _enabled_admin_count(session: AsyncSession) -> int:
    row = await session.execute(
        text("SELECT count(*) FROM users WHERE role = 'admin' AND disabled_at IS NULL")
    )
    return row.scalar_one()


async def _assert_not_last_admin(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Refuse when `user_id` is the only enabled admin (§2).

    Checked before the write, inside the caller's transaction. Two concurrent
    demotions could still both pass this check; the consequences are an
    instance whose only admin is gone, which the CLI can repair. A serializable
    isolation level would close that window at the cost of retries on every
    admin change — not worth it for a rare, recoverable case.
    """
    row = await session.execute(
        text("SELECT role, disabled_at FROM users WHERE id = :id"), {"id": user_id}
    )
    record = row.mappings().first()
    if record is None:
        raise RoleRequiredError("no such user")
    is_enabled_admin = record["role"] == "admin" and record["disabled_at"] is None
    if is_enabled_admin and await _enabled_admin_count(session) <= 1:
        raise LastAdminError("cannot remove the last enabled admin")


async def set_role(session: AsyncSession, *, user_id: uuid.UUID, role: str) -> None:
    """Change a user's role (§2). Refuses to remove the last enabled admin."""
    if role not in VALID_ROLES:
        raise RoleRequiredError(f"unknown role {role!r}")
    if role != "admin":
        await _assert_not_last_admin(session, user_id)
    await session.execute(
        text("UPDATE users SET role = :role WHERE id = :id"),
        {"role": role, "id": user_id},
    )


async def disable_user(session: AsyncSession, *, user_id: uuid.UUID) -> None:
    """Disable an account and cut its sessions (§2)."""
    await _assert_not_last_admin(session, user_id)
    await session.execute(
        text("UPDATE users SET disabled_at = now() WHERE id = :id"), {"id": user_id}
    )
    # Disabling must end existing sessions, not just block new logins.
    await session.execute(text("DELETE FROM sessions WHERE user_id = :id"), {"id": user_id})


async def enable_user(session: AsyncSession, *, user_id: uuid.UUID) -> None:
    """Re-enable an account (§2). Sessions were cut; the user signs in again."""
    await session.execute(
        text("UPDATE users SET disabled_at = NULL WHERE id = :id"), {"id": user_id}
    )
