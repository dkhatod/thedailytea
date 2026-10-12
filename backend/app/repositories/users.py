"""Account creation (docs/auth-and-api.md §1-2, ADR-0001).

The one repository that is not user-scoped: a signup has no `user_id` yet, and
the row it inserts *becomes* the scope for everything after. A login has no
`user_id` either: it finds the account by username. Both are keyed by the
credential the caller presents, not by a scope. Other reads of a user go
through user-scoped repositories.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import EmailTakenError, UsernameTakenError

_USERNAME_CONSTRAINT = "users_username_key"
_EMAIL_INDEX = "users_email_lower_key"


@dataclass(frozen=True)
class CreatedUser:
    """The public columns of a new user. No password hash."""

    id: uuid.UUID
    username: str
    email: str | None
    timezone: str
    role: str


@dataclass(frozen=True)
class Account:
    """A user as login needs it. Carries the hash: never return it to a client."""

    id: uuid.UUID
    username: str
    timezone: str
    role: str
    password_hash: str
    disabled: bool
    onboarded: bool


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, username: str, email: str | None, timezone: str, password_hash: str
    ) -> CreatedUser:
        """Insert a `user`-role account.

        Role is a literal here, never a parameter: admins come from the CLI
        (§2). A duplicate becomes `UsernameTakenError` or `EmailTakenError`,
        decided by the violated constraint, so there is no check-then-insert
        race. The savepoint keeps the caller's transaction usable afterwards.
        """
        try:
            async with self._session.begin_nested():
                row = await self._session.execute(
                    text(
                        "INSERT INTO users (username, email, timezone, password_hash, role)"
                        " VALUES (:username, :email, :timezone, :password_hash, 'user')"
                        " RETURNING id, username, email, timezone, role"
                    ),
                    {
                        "username": username,
                        "email": email,
                        "timezone": timezone,
                        "password_hash": password_hash,
                    },
                )
        except IntegrityError as exc:
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if constraint == _USERNAME_CONSTRAINT:
                raise UsernameTakenError("username is already taken") from None
            if constraint == _EMAIL_INDEX:
                raise EmailTakenError("email is already in use") from None
            raise
        created = row.mappings().one()
        return CreatedUser(
            id=created["id"],
            username=created["username"],
            email=created["email"],
            timezone=created["timezone"],
            role=created["role"],
        )

    async def get_account(self, username: str) -> Account | None:
        """The account for a normalised `username`, or `None`."""
        row = await self._session.execute(
            text(
                "SELECT id, username, timezone, role, password_hash,"
                "       disabled_at IS NOT NULL AS disabled,"
                "       onboarded_at IS NOT NULL AS onboarded"
                " FROM users WHERE username = :username"
            ),
            {"username": username},
        )
        record = row.mappings().first()
        if record is None:
            return None
        return Account(
            id=record["id"],
            username=record["username"],
            timezone=record["timezone"],
            role=record["role"],
            password_hash=record["password_hash"],
            disabled=record["disabled"],
            onboarded=record["onboarded"],
        )

    async def set_password_hash(self, user_id: uuid.UUID, password_hash: str) -> None:
        """Store a hash made with current parameters (transparent upgrade)."""
        await self._session.execute(
            text("UPDATE users SET password_hash = :hash WHERE id = :id"),
            {"hash": password_hash, "id": user_id},
        )
