"""A curated edition's page plans: written once with the edition, read by frame.

A page plan is the frozen display list one frame of one edition is drawn from
(ADR-0088, ADR-0089 §3). It is large — measured 16-139 kB on the seven mockup editions —
so it is a row of its own, and a second frame is a second row.

Two rules, and the table states both rather than this module re-checking them:

- **Written once.** There is no update here: an edition is append-only, so its plans
  are. A second plan for one `(edition_id, frame_id)` is refused by the primary key,
  which raises before any row is replaced.
- **Scoped by the reader.** The repository cannot be built without a `user_id`, so
  another user's edition has no plan at all; the caller answers 404, never 403.

The table stays in `text()` SQL, like `item_reads`: nothing here needs an expression
(`app/models/__init__.py` defines the tables the engine builds queries from).
Nothing commits: the caller owns the transaction, and the plans are written in the same
one as the edition they belong to.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterable, Mapping

from sqlalchemy import text

from app.repositories.base import BaseRepository

_INSERT = text(
    "INSERT INTO edition_page_plans"
    " (edition_id, frame_id, user_id, schema_version, page_plan)"
    " VALUES (:edition_id, :frame_id, :user_id, :schema_version, CAST(:page_plan AS jsonb))"
)

_READ = text(
    "SELECT page_plan FROM edition_page_plans"
    " WHERE user_id = :user_id AND edition_id = :edition_id AND frame_id = :frame_id"
)

_INSERT_WIRE = text(
    "INSERT INTO edition_plan_wire"
    " (edition_id, frame_id, user_id, page_n, gzip, etag)"
    " VALUES (:edition_id, :frame_id, :user_id, :page_n, CAST(:gzip AS bytea), :etag)"
)

_READ_WIRE = text(
    "SELECT gzip, etag FROM edition_plan_wire"
    " WHERE user_id = :user_id AND edition_id = :edition_id"
    " AND frame_id = :frame_id AND page_n = :page_n"
)

class EditionPagePlanRepo(BaseRepository):
    """The page plans of one reader's curated editions."""

    async def add(
        self, *, edition_id: uuid.UUID, plans: Mapping[str, Mapping[str, object]]
    ) -> None:
        """Write one plan per frame, in one statement.

        `plans` maps a frame id to the plan's stored document, which is the contract's
        own JSON: the row carries the same schema number inside it as beside it, so a
        reader of either can parse the plan.
        """
        rows = [
            {
                "edition_id": edition_id,
                "frame_id": frame_id,
                "user_id": self.user_id,
                "schema_version": plan["schema_version"],
                "page_plan": _json(plan),
            }
            for frame_id, plan in plans.items()
        ]
        if rows:
            await self.session.execute(_INSERT, rows)

    async def read(self, *, edition_id: uuid.UUID, frame_id: str) -> dict[str, object] | None:
        """One frame's plan, or `None` when this reader has no such plan."""
        result = await self.session.execute(
            _READ,
            {"user_id": self.user_id, "edition_id": edition_id, "frame_id": frame_id},
        )
        plan = result.scalar_one_or_none()
        return plan if isinstance(plan, dict) else None

    async def add_wire(
        self, *, edition_id: uuid.UUID, artifacts: Iterable[Mapping[str, object]]
    ) -> None:
        """Write the precompressed readable slices of one edition's frames, once.

        `artifacts` are `{frame_id, page_n, gzip, etag}` rows computed at publish by
        `app.services.reader_plan`: `page_n = 0` is the whole frame, `n` one page.
        The caller owns the transaction; the rows are write-once like the plans.
        """
        rows = [
            {
                "edition_id": edition_id,
                "frame_id": artifact["frame_id"],
                "user_id": self.user_id,
                "page_n": artifact["page_n"],
                "gzip": artifact["gzip"],
                "etag": artifact["etag"],
            }
            for artifact in artifacts
        ]
        if rows:
            await self.session.execute(_INSERT_WIRE, rows)

    async def read_wire(
        self, *, edition_id: uuid.UUID, frame_id: str, page_n: int
    ) -> tuple[bytes, str] | None:
        """One stored slice's gzip bytes and ETag, or `None` when it was not stored."""
        row = (
            await self.session.execute(
                _READ_WIRE,
                {
                    "user_id": self.user_id,
                    "edition_id": edition_id,
                    "frame_id": frame_id,
                    "page_n": page_n,
                },
            )
        ).one_or_none()
        if row is None:
            return None
        return bytes(row[0]), str(row[1])


def _json(plan: Mapping[str, object]) -> str:
    """One plan as JSON text, for the `jsonb` column.

    Sorted keys and a fixed separator: the stored bytes of one plan depend on the plan,
    not on the order a dict happened to be built in.
    """
    return json.dumps(plan, sort_keys=True, separators=(",", ":"))
