"""The reader's precompressed page-plan slices, stored once at publish (ADR-0197).

The reader wire is the projected plan (`app.services.reader_plan`), one page at a time,
with gzip-9 bytes and a strong ETag computed once at publish instead of per request.
A slice row is `page_n = 0` for the whole frame and `page_n = n` for page `n`.

Write-once and reader-scoped like the plans: the rows are written in the same
transaction as the edition (`edition_publish.write_edition`), the primary key refuses
a second row for one slice, every read filters by `user_id`, and the rows die with
their edition (`ON DELETE CASCADE`).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping

from sqlalchemy import text

from app.repositories.base import BaseRepository
from app.repositories.page_plans import EditionPagePlanRepo

_INSERT = text(
    "INSERT INTO edition_plan_wire"
    " (edition_id, frame_id, user_id, page_n, gzip, etag)"
    " VALUES (:edition_id, :frame_id, :user_id, :page_n, CAST(:gzip AS bytea), :etag)"
)

_READ = text(
    "SELECT gzip, etag FROM edition_plan_wire"
    " WHERE user_id = :user_id AND edition_id = :edition_id"
    " AND frame_id = :frame_id AND page_n = :page_n"
)


class EditionPlanWireRepo(BaseRepository):
    """The precompressed reader slices of one reader's curated editions."""

    @classmethod
    def beside(cls, plans: EditionPagePlanRepo) -> EditionPlanWireRepo:
        """The wire rows on the same session and reader as a plan repository.

        `write_edition` receives one plan repository and owns the same transaction; this
        keeps that call signature while the wire keeps its own table and SQL owner.
        """
        return cls(plans._session, user_id=plans.user_id)

    async def add_wire(
        self, *, edition_id: uuid.UUID, artifacts: Iterable[Mapping[str, object]]
    ) -> None:
        """Write the precompressed reader slices of one edition's frames, once.

        `artifacts` are `{frame_id, page_n, gzip, etag}` rows computed at publish by
        `app.services.reader_plan`: `page_n = 0` is the whole frame, `n` one page. The
        caller owns the transaction; the rows are write-once like the plans.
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
            await self._session.execute(_INSERT, rows)

    async def read_wire(
        self, *, edition_id: uuid.UUID, frame_id: str, page_n: int
    ) -> tuple[bytes, str] | None:
        """One stored slice's gzip bytes and ETag, or `None` when it was not stored."""
        row = (
            await self._session.execute(
                _READ,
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
