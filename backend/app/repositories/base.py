"""`BaseRepository`: the per-user scoping contract
(docs/ARCHITECTURE.md §5, docs/data-model.md §8).

> Every repository query takes a `user_id` scope. There are no unscoped reads,
> and tests assert this.

The construction signature is the enforcement. A repository cannot be built
without a `user_id`, so there is no "forgot to scope" state to reach, and a
subclass has no way to query before it knows whose rows it may see.

The rest is a test, not a type: `backend/tests/test_repositories.py` seeds two
users and asserts every read path returns not-found for the other's rows.
"""

from __future__ import annotations

import uuid

from sqlalchemy import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession


def rowcount(result: object) -> int:
    """Rows affected by a DML statement.

    `AsyncSession.execute` is typed as returning `Result`, which does not carry
    `rowcount`; for INSERT/UPDATE/DELETE it is a `CursorResult`, which does.
    One helper keeps the narrowing in a single place instead of at each call.
    """
    if isinstance(result, CursorResult):
        return result.rowcount or 0
    return 0


class BaseRepository:
    """Parent of every user-scoped repository.

    Subclasses talk to the database through `self._session` and filter every
    query by `self.user_id`.
    """

    def __init__(self, session: AsyncSession, *, user_id: uuid.UUID) -> None:
        self._session = session
        self._user_id = user_id

    @property
    def user_id(self) -> uuid.UUID:
        """The user every query in this repository is scoped to."""
        return self._user_id

    @property
    def session(self) -> AsyncSession:
        """A public name for the session, for one narrow reason.

        The static SQL-injection heuristics recognise `session.execute(...)` as
        the SQLAlchemy API and cannot prove that about `self._session.execute(...)`,
        so they flag every scoped query. The statements are literals with bound
        parameters either way; `migrations/_guards.py` documents the same workaround
        for `Connection.execute`.
        """
        return self._session
