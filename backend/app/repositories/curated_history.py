"""What earlier editions did, by id only: the curated editor's history (design §7.3).

The editor may not read the paper back: its memory is a set of ids and days, so a
decision model can reason about what has been printed and what the reader opened
without ever touching the text. Two reads answer it:

- **featured** — items listed by a past edition that its editorial plan also selected as
  features, and the day each one printed. Legacy editions without a feature list retain
  their previous listed-item history (`editions.local_date` is the reader's calendar day);
- **opened** — the items the reader opened from an edition (`item_reads`).

Both are scoped by the reader and bounded by one `since` instant, which the caller
computes from its injected clock (`now - HISTORY_DAYS`), so a test can state the window it
means. Nothing here commits.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import text

from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class CuratedMemory:
    """The paper's recent past: the items it printed, and the items the reader opened."""

    featured: dict[str, date] = field(default_factory=dict)
    opened: frozenset[str] = field(default_factory=frozenset)


class CuratedHistoryRepo(BaseRepository):
    """The two reads the curated editor's history is made of."""

    async def read(self, *, profile_id: uuid.UUID, since: datetime) -> CuratedMemory:
        """What this paper printed and this reader opened since `since`, by item id."""
        featured = await self.session.execute(
            text(
                "SELECT v.item_id, max(e.local_date) AS printed_on"
                " FROM edition_items ei"
                " JOIN editions e ON e.id = ei.edition_id"
                " JOIN item_versions v ON v.id = ei.item_version_id"
                " WHERE ei.user_id = :user_id AND e.user_id = :user_id"
                "   AND v.user_id = :user_id AND e.paper_id = :profile_id"
                "   AND e.composed_at >= :since"
                "   AND (e.composition_plan -> 'editorial' -> 'features' IS NULL"
                "        OR EXISTS ("
                "          SELECT 1 FROM jsonb_array_elements("
                "            e.composition_plan -> 'editorial' -> 'features'"
                "          ) AS feature"
                "          WHERE feature ->> 'item_id' = v.item_id::text"
                "        ))"
                " GROUP BY v.item_id"
            ),
            {"user_id": self.user_id, "profile_id": profile_id, "since": since},
        )
        # Opened is this paper's evidence, reached through the edition the
        # reader actually opened: an open in another paper (even of the same
        # version) must never enter this paper's history (slice D).
        opened = await self.session.execute(
            text(
                "SELECT DISTINCT ir.item_id FROM item_reads ir"
                " JOIN editions e ON e.id = ir.edition_id"
                " WHERE ir.user_id = :user_id AND e.user_id = :user_id"
                "   AND e.paper_id = :profile_id AND ir.read_at >= :since"
            ),
            {"user_id": self.user_id, "profile_id": profile_id, "since": since},
        )
        return CuratedMemory(
            featured={str(row["item_id"]): row["printed_on"] for row in featured.mappings()},
            opened=frozenset(str(item_id) for (item_id,) in opened),
        )
