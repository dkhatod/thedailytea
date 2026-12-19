"""Parking other papers' slots for the scheduler end-to-end tests.

Leftover profiles from earlier test files in the same worker database may have no
`next_compose_at` (never scheduled). `schedule_due` treats a paper with no slot as
unscheduled and seeds it one inside the lead window, so those profiles must be parked too;
only the paper the running test makes should be due.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import text

from app.db import Database

#: Far enough that no test slot can reach it: a parked profile is not due.
PARKED = datetime(2099, 1, 1, tzinfo=UTC)


async def park_due_profiles(database: Database) -> list[tuple[uuid.UUID, datetime | None]]:
    """Move every due or unscheduled profile out of reach; report what moved."""
    async with database.session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT id, next_compose_at FROM profiles"
                    " WHERE next_compose_at IS NULL OR next_compose_at < :parked"
                ),
                {"parked": PARKED},
            )
        ).all()
        if rows:
            await session.execute(
                text(
                    "UPDATE profiles SET next_compose_at = :parked"
                    " WHERE next_compose_at IS NULL OR next_compose_at < :parked"
                ),
                {"parked": PARKED},
            )
            await session.commit()
    return [(row[0], row[1]) for row in rows]


async def unpark_profiles(
    database: Database, parked: list[tuple[uuid.UUID, datetime | None]]
) -> None:
    """Put the parked slots back exactly as they were (NULL stays NULL)."""
    if not parked:
        return
    # One executemany, not a statement per row: a round trip each made teardown
    # take seconds. Compare-and-set keeps a row changed while parked unchanged.
    async with database.session_factory() as session:
        await session.execute(
            text(
                "UPDATE profiles SET next_compose_at = :w"
                " WHERE id = :i AND next_compose_at = :parked"
            ),
            [{"w": when, "i": paper_id, "parked": PARKED} for paper_id, when in parked],
        )
        await session.commit()
