"""User-scoped connection queries (ADR-0111, docs/schema.md).

Every statement is filtered by `user_id`, like every other repository. Tokens
are stored **already encrypted**: this layer never sees a token in the clear,
and a read that does not need them (`list`, `get`) does not select them, so a
token cannot ride along into a response by accident.
"""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError


@dataclass(frozen=True)
class Connection:
    """A connection as the API shows it: who, how, and whether it works. No tokens."""

    id: uuid.UUID
    provider: str
    external_account_id: str
    display_name: str
    scopes: list[str]
    status: str
    created_at: dt.datetime


@dataclass(frozen=True)
class StoredTokens:
    """What is stored for a connection, still encrypted."""

    connection: Connection
    refresh_token_encrypted: bytes | None
    access_token_encrypted: bytes | None
    access_expires_at: dt.datetime | None


@dataclass(frozen=True)
class SignInState:
    """A started sign-in, as the callback needs it."""

    provider: str
    code_verifier_encrypted: bytes
    return_to: str


_COLUMNS = "id, provider, external_account_id, display_name, scopes, status, created_at"


def _connection(record: RowMapping) -> Connection:
    return Connection(
        id=record["id"],
        provider=record["provider"],
        external_account_id=record["external_account_id"],
        display_name=record["display_name"],
        scopes=list(record["scopes"]),
        status=record["status"],
        created_at=record["created_at"],
    )


class ConnectionRepository(BaseRepository):
    async def create_state(
        self,
        *,
        provider: str,
        state_hash: str,
        code_verifier_encrypted: bytes,
        return_to: str,
        expires_at: dt.datetime,
    ) -> None:
        """Remember a sign-in that is about to start. Also sweeps this user's old ones."""
        await self._session.execute(
            text(
                "DELETE FROM connection_states"
                " WHERE user_id = :user_id AND (used_at IS NOT NULL OR expires_at < :now)"
            ),
            {"user_id": self.user_id, "now": dt.datetime.now(dt.UTC)},
        )
        await self._session.execute(
            text(
                "INSERT INTO connection_states"
                " (user_id, provider, state_hash, code_verifier_encrypted, return_to, expires_at)"
                " VALUES (:user_id, :provider, :hash, :verifier, :return_to, :expires)"
            ),
            {
                "user_id": self.user_id,
                "provider": provider,
                "hash": state_hash,
                "verifier": code_verifier_encrypted,
                "return_to": return_to,
                "expires": expires_at,
            },
        )

    async def consume_state(
        self, *, provider: str, state_hash: str, now: dt.datetime
    ) -> SignInState | None:
        """Use a state, once. `None` when it is unknown, expired, used, or another user's.

        One statement marks it used and returns it, so two callbacks with the
        same state cannot both succeed, and the `user_id` filter is what stops
        one user completing another's sign-in.
        """
        row = await self._session.execute(
            text(
                "UPDATE connection_states SET used_at = :now"
                " WHERE state_hash = :hash AND user_id = :user_id AND provider = :provider"
                " AND used_at IS NULL AND expires_at > :now"
                " RETURNING provider, code_verifier_encrypted, return_to"
            ),
            {"hash": state_hash, "user_id": self.user_id, "provider": provider, "now": now},
        )
        record = row.mappings().first()
        if record is None:
            return None
        return SignInState(
            provider=record["provider"],
            code_verifier_encrypted=bytes(record["code_verifier_encrypted"]),
            return_to=record["return_to"],
        )

    async def upsert(
        self,
        *,
        provider: str,
        external_account_id: str,
        display_name: str,
        scopes: list[str],
        refresh_token_encrypted: bytes | None,
        access_token_encrypted: bytes | None,
        access_expires_at: dt.datetime | None,
    ) -> Connection:
        """Store a connection, or bring back the one for the same provider account.

        The same account connected again reuses its row (and so its id), which
        is what lets sources that point at it work again after a reconnect.
        """
        row = await self._session.execute(
            text(
                "INSERT INTO connections (user_id, provider, external_account_id, display_name,"  # noqa: S608 - a fixed column list, no user input
                " scopes, refresh_token_encrypted, access_token_encrypted, access_expires_at,"
                " status) VALUES (:user_id, :provider, :account, :name, :scopes, :refresh,"
                " :access, :expires, 'connected')"
                " ON CONFLICT (user_id, provider, external_account_id) DO UPDATE SET"
                " display_name = EXCLUDED.display_name, scopes = EXCLUDED.scopes,"
                " refresh_token_encrypted = EXCLUDED.refresh_token_encrypted,"
                " access_token_encrypted = EXCLUDED.access_token_encrypted,"
                " access_expires_at = EXCLUDED.access_expires_at, status = 'connected'"
                f" RETURNING {_COLUMNS}"
            ),
            {
                "user_id": self.user_id,
                "provider": provider,
                "account": external_account_id,
                "name": display_name,
                "scopes": scopes,
                "refresh": refresh_token_encrypted,
                "access": access_token_encrypted,
                "expires": access_expires_at,
            },
        )
        return _connection(row.mappings().one())

    async def list(self) -> list[Connection]:
        rows = await self._session.execute(
            text(
                f"SELECT {_COLUMNS} FROM connections WHERE user_id = :user_id ORDER BY created_at"  # noqa: S608 - a fixed column list, no user input
            ),
            {"user_id": self.user_id},
        )
        return [_connection(record) for record in rows.mappings().all()]

    async def get(self, connection_id: uuid.UUID) -> Connection:
        row = await self._session.execute(
            text(f"SELECT {_COLUMNS} FROM connections WHERE id = :id AND user_id = :user_id"),  # noqa: S608 - a fixed column list, no user input
            {"id": connection_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("connection")
        return _connection(record)

    async def tokens_for_update(self, connection_id: uuid.UUID) -> StoredTokens:
        """The stored tokens, with the row locked until the transaction ends.

        The lock is what makes two fetches that both find an expired access
        token refresh it once: the second waits, then reads the new one.
        """
        row = await self._session.execute(
            text(
                f"SELECT {_COLUMNS}, refresh_token_encrypted, access_token_encrypted,"  # noqa: S608 - a fixed column list, no user input
                " access_expires_at FROM connections"
                " WHERE id = :id AND user_id = :user_id FOR UPDATE"
            ),
            {"id": connection_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("connection")
        return StoredTokens(
            connection=_connection(record),
            refresh_token_encrypted=_bytes(record["refresh_token_encrypted"]),
            access_token_encrypted=_bytes(record["access_token_encrypted"]),
            access_expires_at=record["access_expires_at"],
        )

    async def update_tokens(
        self,
        connection_id: uuid.UUID,
        *,
        access_token_encrypted: bytes,
        access_expires_at: dt.datetime,
        refresh_token_encrypted: bytes | None,
    ) -> None:
        """Store a refreshed access token. The refresh token changes only when the
        provider rotated it (`None` keeps the stored one)."""
        result = await self._session.execute(
            text(
                "UPDATE connections SET access_token_encrypted = :access,"
                " access_expires_at = :expires,"
                " refresh_token_encrypted = coalesce(:refresh, refresh_token_encrypted),"
                " status = 'connected'"
                " WHERE id = :id AND user_id = :user_id"
            ),
            {
                "id": connection_id,
                "user_id": self.user_id,
                "access": access_token_encrypted,
                "expires": access_expires_at,
                "refresh": refresh_token_encrypted,
            },
        )
        if rowcount(result) == 0:
            raise NotFoundError("connection")

    async def clear_tokens(self, connection_id: uuid.UUID) -> Connection:
        """Forget the tokens and mark the connection as needing a reconnect.

        Used when the user disconnects and when the provider rejects the refresh
        token. The row stays, so reconnecting the same account restores it.
        """
        row = await self._session.execute(
            text(
                "UPDATE connections SET refresh_token_encrypted = NULL,"  # noqa: S608 - a fixed column list, no user input
                " access_token_encrypted = NULL, access_expires_at = NULL,"
                " status = 'needs_reconnect'"
                f" WHERE id = :id AND user_id = :user_id RETURNING {_COLUMNS}"
            ),
            {"id": connection_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("connection")
        return _connection(record)


def _bytes(value: object) -> bytes | None:
    return bytes(value) if value is not None else None  # type: ignore[arg-type]
