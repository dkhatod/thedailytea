"""Account creation (docs/auth-and-api.md §1-2, ADR-0001).

The one repository that is not user-scoped: a signup has no `user_id` yet, and
the row it inserts *becomes* the scope for everything after. It creates and
nothing else. Reads of an existing user go through user-scoped repositories.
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
