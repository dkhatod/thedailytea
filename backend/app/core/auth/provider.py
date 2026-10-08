"""The `AuthProvider` interface (docs/auth-and-api.md §1).

§1: "username and password is the only implementation. OAuth/OIDC or passkeys
can be added behind it."

So this module defines the seam: a Protocol plus one implementation. The
Protocol describes what the rest of the app needs from *any* future provider,
which is deliberately as small as possible — turn a credential into a user,
and nothing else. Session lifetime, revocation and roles are not provider
concerns; they are the same whichever way a user authenticated.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.core.auth.errors import InvalidCredentialsError
from app.core.auth.passwords import verify_password
from app.core.auth.sessions import IDLE_TTL


@dataclass(frozen=True)
class SessionRecord:
    """A newly created session, as returned to the caller.

    `raw_token` is the only time the raw token exists outside the client's
    cookie; it is never persisted (§1: hash-only storage).
    """

    session_id: uuid.UUID
    user_id: uuid.UUID
    raw_token: str
    expires_at: dt.datetime


class AuthProvider(Protocol):
    """Turns a credential into a user id.

    A future OAuth provider implements this and nothing else. It must raise
    `InvalidCredentialsError` for *every* failed authentication, whatever the
    cause, so callers cannot accidentally distinguish them (§1).
    """

    async def authenticate(
        self, session: AsyncSession, username: str, password: str
    ) -> uuid.UUID: ...


class PasswordAuthProvider:
    """Username + password, checked against `users.password_hash` (§1)."""

    async def authenticate(self, session: AsyncSession, username: str, password: str) -> uuid.UUID:
        """Return the user id, or raise `InvalidCredentialsError`.

        One error for every failure path — unknown username, wrong password,
        disabled account. The caller cannot tell them apart, which is the
        point: §1 requires failure responses that do not reveal whether a
        username is registered.
        """
        row = await session.execute(
            text("SELECT id, password_hash, disabled_at FROM users WHERE username = :username"),
            {"username": username},
        )
        record = row.mappings().first()
        if record is None:
            raise InvalidCredentialsError()
        if record["disabled_at"] is not None:
            raise InvalidCredentialsError()
        if not verify_password(record["password_hash"], password):
            raise InvalidCredentialsError()
        return record["id"]

    async def sign_in(
        self, session: AsyncSession, username: str, password: str
    ) -> tuple[str, SessionRecord]:
        """Authenticate and open a session. Returns `(raw_token, record)`."""
        user_id = await self.authenticate(session, username, password)
        return await create_session(session, user_id)


async def create_session(session: AsyncSession, user_id: uuid.UUID) -> tuple[str, SessionRecord]:
    """Insert a session row for `user_id`. Returns `(raw_token, record)`."""
    raw_token, digest = tokens.new_session_token()
    now = dt.datetime.now(dt.UTC)
    expires_at = now + IDLE_TTL
    row = await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at, last_seen_at, created_at)"
            " VALUES (:user_id, :token_hash, :expires_at, :now, :now)"
            " RETURNING id, expires_at"
        ),
        {
            "user_id": user_id,
            "token_hash": digest,
            "expires_at": expires_at,
            "now": now,
        },
    )
    created = row.mappings().one()
    return raw_token, SessionRecord(
        session_id=created["id"],
        user_id=user_id,
        raw_token=raw_token,
        expires_at=created["expires_at"],
    )
