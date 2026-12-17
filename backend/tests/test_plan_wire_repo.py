"""The precompressed plan slices' repository: write-once, reader-scoped, dies with its edition.

The plan rows' tests live in `test_curated_page_plans_repo.py`; the wire table has its
own SQL owner (`app.repositories.plan_wire`) and its own scoping proof (ADR-0196).
"""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.plan_wire import EditionPlanWireRepo
from tests.support import make_user
from tests.test_curated_page_plans_repo import edition

pytestmark = pytest.mark.slow


async def test_a_wire_slice_is_stored_once_and_scoped_by_the_reader(
    session: AsyncSession,
) -> None:
    """The precompressed slice rows are write-once, reader-scoped and die with the edition."""
    owner = await make_user(session)
    other = await make_user(session)
    _, edition_id = await edition(session, user_id=owner)
    repo = EditionPlanWireRepo(session, user_id=owner)
    artifacts = [
        {"frame_id": "a4", "page_n": 0, "gzip": b"\x1f\x8bwhole", "etag": '"whole"'},
        {"frame_id": "a4", "page_n": 1, "gzip": b"\x1f\x8bpage", "etag": '"page"'},
    ]
    await repo.add_wire(edition_id=edition_id, artifacts=artifacts)
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=0) == (
        b"\x1f\x8bwhole",
        '"whole"',
    )
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=1) == (
        b"\x1f\x8bpage",
        '"page"',
    )
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=2) is None
    assert (
        await EditionPlanWireRepo(session, user_id=other).read_wire(
            edition_id=edition_id, frame_id="a4", page_n=0
        )
        is None
    )
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await repo.add_wire(edition_id=edition_id, artifacts=[artifacts[0]])
    await session.execute(text("DELETE FROM editions WHERE id = :e"), {"e": edition_id})
    assert await repo.read_wire(edition_id=edition_id, frame_id="a4", page_n=0) is None
