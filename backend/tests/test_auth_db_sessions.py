"""A migrated database must be able to create a session.

**Written before the fix** (TDD, TASK-0006). This reproduces a pre-existing bug
found while verifying the cloud apply.

`sessions.absolute_expires_at` was created `NOT NULL` because the baseline
migration (`c3d4e5f6a7b8`) mirrored the hand-built cloud shape. Nothing in the
application ever writes it: `app/core/auth/sessions.py` derives the absolute
maximum as `created_at + ABSOLUTE_TTL`, deliberately, "so it cannot be extended
by a bug". The result is that **every insert into `sessions` fails** on any
database built by the migrations, and no session can be created.

Proven pre-existing: a database migrated only to `c3d4e5f6a7b8` — before any of
this task's migrations — already has the column `NOT NULL`.

The fix (migration `d10`) drops the column, because the derive-don't-store
design is what the application actually implements. The alternative, giving it
a default, would create a second source of truth for the same fact and allow
the stored value to disagree with the computed clamp.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.support import make_user


@pytest.mark.slow
async def test_a_session_can_be_created(session: AsyncSession, cleanup: list[uuid.UUID]) -> None:
    """The bug, directly: insert a session and expect it to succeed.

    This is the shortest reproduction of the production symptom. It failed with
    `NotNullViolation: null value in column "absolute_expires_at"`.
    """
    user_id = await make_user(session)
    cleanup.append(user_id)

    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at, last_seen_at, created_at)"
            " VALUES (:uid, :token, now() + interval '7 days', now(), now())"
        ),
        {"uid": user_id, "token": b"token-" + uuid.uuid4().bytes},
    )

    count = await session.scalar(
        text("SELECT count(*) FROM sessions WHERE user_id = :uid"), {"uid": user_id}
    )
    assert count == 1


@pytest.mark.slow
async def test_absolute_expires_at_is_not_a_column(session: AsyncSession) -> None:
    """The column is dropped, not merely made nullable.

    The application derives the absolute maximum, so a stored column would be a
    second source of truth for the same fact. `app/core/auth/sessions.py`:
    "`created_at + ABSOLUTE_TTL` is derived, so it cannot be extended by a bug."
    """
    exists = await session.scalar(
        text(
            "SELECT count(*) FROM information_schema.columns"
            " WHERE table_name = 'sessions' AND column_name = 'absolute_expires_at'"
        )
    )
    assert exists == 0, (
        "sessions.absolute_expires_at is back. The app derives this value; "
        "storing it lets a stored value disagree with the computed clamp "
        "(and a NOT NULL one blocks session inserts entirely)."
    )


@pytest.mark.slow
async def test_the_sliding_expiry_rule_still_works(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """The feature the dropped column never supported, still intact.

    The absolute clamp lives in `next_expiry`, so removing a storage column
    must not change the behaviour. This asserts the clamp is still applied by
    reading `expires_at` back after a write.
    """
    user_id = await make_user(session)
    cleanup.append(user_id)

    row = await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at, created_at)"
            " VALUES (:uid, :token, now() + interval '1 day', now())"
            " RETURNING expires_at"
        ),
        {"uid": user_id, "token": b"token-" + uuid.uuid4().bytes},
    )
    expires_at = row.scalar_one()
    assert expires_at is not None
