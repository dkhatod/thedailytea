"""User-scoped session queries (docs/auth-and-api.md §1, §3).

`sessions` is the first user-scoped resource, so this is the first
`BaseRepository` subclass and the worked example of the scoping rule
(docs/data-model.md §8): every statement filters by `user_id`, and a row that
is not the caller's is reported as `NotFoundError` (404), never forbidden.

`verify_session` is deliberately **not** here. It resolves a token before any
user is known, so it has no `user_id` to scope by; it stays in the auth service,
keyed by token digest.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.core.auth import tokens
from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError


@dataclass(frozen=True)
class SessionSummary:
    """One row of the user's session list (§1: users can list their sessions)."""

    id: uuid.UUID
    created_at: dt.datetime
    last_seen_at: dt.datetime
    expires_at: dt.datetime
    is_current: bool


class SessionRepository(BaseRepository):
    """Reads and revokes one user's sessions. Every query filters by `user_id`."""

    async def list(self, *, current_token: str) -> list[SessionSummary]:
        """This user's sessions, newest first, the caller's marked (§1)."""
        current_digest = tokens.hash_token(current_token)
        rows = await self._session.execute(
            text(
                "SELECT id, created_at, last_seen_at, expires_at, token_hash"
                " FROM sessions WHERE user_id = :user_id"
                " ORDER BY created_at DESC"
            ),
            {"user_id": self.user_id},
        )
        return [self._summary(row, current_digest=current_digest) for row in rows.mappings()]

    async def get(
        self, session_id: uuid.UUID, *, current_token: str | None = None
    ) -> SessionSummary:
        """One of this user's sessions, or `NotFoundError` (404).

        Passing `current_token` marks the row as the caller's current session;
        without it `is_current` is False.
        """
        row = await self._session.execute(
            text(
                "SELECT id, created_at, last_seen_at, expires_at, token_hash"
                " FROM sessions WHERE id = :id AND user_id = :user_id"
            ),
            {"id": session_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("session")
        digest = tokens.hash_token(current_token) if current_token is not None else None
        return self._summary(record, current_digest=digest)

    async def revoke(self, session_id: uuid.UUID) -> None:
        """Revoke one of this user's sessions, or raise `NotFoundError` (404).

        A delete that matches no row is the same answer as one that matches
        another user's row, so the caller cannot probe (§3).
        """
        result = await self._session.execute(
            text("DELETE FROM sessions WHERE id = :id AND user_id = :user_id"),
            {"id": session_id, "user_id": self.user_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("session")

    async def revoke_others(self, *, keep_token: str) -> int:
        """Revoke this user's sessions except the one presenting `keep_token`."""
        result = await self._session.execute(
            text("DELETE FROM sessions WHERE user_id = :user_id AND token_hash <> :keep"),
            {"user_id": self.user_id, "keep": tokens.hash_token(keep_token)},
        )
        return rowcount(result)

    async def revoke_all(self) -> int:
        """Revoke every session for this user. Used when disabling an account."""
        result = await self._session.execute(
            text("DELETE FROM sessions WHERE user_id = :user_id"),
            {"user_id": self.user_id},
        )
        return rowcount(result)

    @staticmethod
    def _summary(row: RowMapping, *, current_digest: bytes | None) -> SessionSummary:
        return SessionSummary(
            id=row["id"],
            created_at=row["created_at"],
            last_seen_at=row["last_seen_at"],
            expires_at=row["expires_at"],
            is_current=(
                current_digest is not None and tokens.as_bytes(row["token_hash"]) == current_digest
            ),
        )
