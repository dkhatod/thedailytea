"""Committed rows are swept when the database test ends."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.support import make_user

pytestmark = pytest.mark.slow

LEAKED: list[uuid.UUID] = []
COUNT = text(
    "SELECT (SELECT count(*) FROM users WHERE id = ANY(:ids)),"
    " (SELECT count(*) FROM papers WHERE user_id = ANY(:ids))"
)


async def test_committed_rows_are_swept_after_the_test(session: AsyncSession) -> None:
    user = await make_user(session)
    await session.execute(
        text(
            "INSERT INTO papers (user_id, name, schedule)"
            " VALUES (:u, 'Temp', '{\"schema\": 1}'::jsonb)"
        ),
        {"u": user},
    )
    await session.commit()
    LEAKED.append(user)
    assert user not in (None, uuid.UUID(int=0))


async def test_the_committed_rows_did_not_survive(session: AsyncSession) -> None:
    assert LEAKED, "run the previous case first in this file"
    assert tuple((await session.execute(COUNT, {"ids": LEAKED})).one()) == (0, 0)
