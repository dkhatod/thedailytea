"""A curated edition's page plans: written once with the edition, read by frame.

A page plan is the frozen display list one frame of one edition is drawn from
(ADR-0088, ADR-0089 §3). The stored document is canonical JSON packed with brotli
quality 11 in a bytea column; reads decode it back to the same document.

Two rules, and the table states both rather than this module re-checking them:

- **Written once.** There is no update here: an edition is append-only, so its plans
  are. A second plan for one `(edition_id, frame_id)` is refused by the primary key,
  which raises before any row is replaced.
- **Scoped by the reader.** The repository cannot be built without a `user_id`, so
  another user's edition has no plan at all; the caller answers 404, never 403.

Nothing commits: the caller owns the transaction, and the plans are written in the same
one as the edition they belong to.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping

from sqlalchemy import text

from app.core.storage_codec import pack_json, unpack_json
from app.repositories.base import BaseRepository

_INSERT = text(
    "INSERT INTO edition_page_plans"
    " (edition_id, frame_id, user_id, page_plan)"
    " VALUES (:edition_id, :frame_id, :user_id, :page_plan)"
)

_READ = text(
    "SELECT page_plan FROM edition_page_plans"
    " WHERE user_id = :user_id AND edition_id = :edition_id AND frame_id = :frame_id"
)


class EditionPagePlanRepo(BaseRepository):
    """The page plans of one reader's curated editions."""

    async def add(
        self, *, edition_id: uuid.UUID, plans: Mapping[str, Mapping[str, object]]
    ) -> None:
        """Write one brotli-packed plan per frame, in one statement."""
        rows = [
            {
                "edition_id": edition_id,
                "frame_id": frame_id,
                "user_id": self.user_id,
                "page_plan": pack_json(plan),
            }
            for frame_id, plan in plans.items()
        ]
        if rows:
            await self.session.execute(_INSERT, rows)

    async def read(self, *, edition_id: uuid.UUID, frame_id: str) -> dict[str, object] | None:
        """One frame's decoded plan, or `None` when this reader has no such plan."""
        result = await self.session.execute(
            _READ,
            {"user_id": self.user_id, "edition_id": edition_id, "frame_id": frame_id},
        )
        packed = result.scalar_one_or_none()
        if packed is None:
            return None
        plan = unpack_json(bytes(packed))
        return plan if isinstance(plan, dict) else None
