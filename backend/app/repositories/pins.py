"""The pin's store: one statement, in the transaction that writes the edition (`TASK-DK0334`).

A pin is a rule for one edition. Spending it is a compare-and-swap, not a write-then-check, because
two composes can read the same pin: the second to arrive must find it gone and refuse by name rather
than print the reader's exception twice. It is not part of `ProfileRepository` for the reason that
file already had a second job — a profile is read and written by the settings surface, and a pin
has one operation with transaction semantics that only the composer calls.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import rowcount


class PinStore:
    def __init__(self, session: AsyncSession, *, user_id: uuid.UUID) -> None:
        self._session = session
        self.user_id = user_id

    async def spend(self, profile_id: uuid.UUID) -> bool:
        """Remove the paper's pin, if it still has one. True when this call spent it.

        The caller runs this in the same transaction as the edition's insert, so a crash before the
        commit loses the paper **and** the consume together; a crash between two transactions would
        leave a pin that prints twice.

        The compare-and-swap is `layout ? 'pin'`, not a value comparison: two attempts that read the
        same pin both plan it, and the second to find it gone refuses by name.
        """
        row = await self._session.execute(
            text(
                "UPDATE profiles SET layout = layout #- '{pin}'"
                " WHERE id = :p AND user_id = :u AND layout ? 'pin'"
            ),
            {"p": profile_id, "u": self.user_id},
        )
        return rowcount(row) == 1
