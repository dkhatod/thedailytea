"""The edition-bound recompressed pictures: stored once with the edition, read by digest.

A picture row is write-once like the page plans and wire slices around it, owned by one edition
and one reader, and dies with its edition. Every read filters by `user_id`
and `edition_id`; a foreign or unknown row is simply not found.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence

from sqlalchemy import text

from app.repositories.base import BaseRepository
from app.repositories.page_plans import EditionPagePlanRepo

_INSERT = text(
    "INSERT INTO edition_pictures"
    " (edition_id, user_id, digest, source_digest, input_digest, transform, source_transform,"
    " source_url, credit, media_type, width_px, height_px, bytes)"
    " VALUES (:edition_id, :user_id, :digest, :source_digest, :input_digest, :transform,"
    " :source_transform, :source_url, :credit, :media_type, :width_px, :height_px,"
    " CAST(:bytes AS bytea))"
)
_READ = text(
    "SELECT edition_id, digest, source_digest, input_digest, transform, source_transform,"
    " source_url, credit, media_type, width_px, height_px, bytes"
    " FROM edition_pictures WHERE user_id = :user_id AND edition_id = :edition_id"
    " AND digest = :digest"
)
_LIST = text(
    "SELECT edition_id, digest, source_digest, input_digest, transform, source_transform,"
    " source_url, credit, media_type, width_px, height_px, bytes"
    " FROM edition_pictures WHERE user_id = :user_id AND edition_id = :edition_id"
    " ORDER BY digest"
)


class EditionPictureRepo(BaseRepository):
    """The recompressed pictures of one reader's editions."""

    @classmethod
    def beside(cls, plans: EditionPagePlanRepo) -> EditionPictureRepo:
        return cls(plans.session, user_id=plans.user_id)

    async def add(self, *, edition_id: uuid.UUID, rows: Sequence[Mapping[str, object]]) -> None:
        values = [
            {
                "edition_id": edition_id,
                "user_id": self.user_id,
                "digest": row["digest"],
                "source_digest": row["source_digest"],
                "input_digest": row["input_digest"],
                "transform": row["transform"],
                "source_transform": row.get("source_transform"),
                "source_url": row["source_url"],
                "credit": row.get("credit"),
                "media_type": row["media_type"],
                "width_px": row["width_px"],
                "height_px": row["height_px"],
                "bytes": row["bytes"],
            }
            for row in rows
        ]
        if values:
            await self.session.execute(_INSERT, values)

    async def read(self, *, edition_id: uuid.UUID, digest: str) -> dict[str, object] | None:
        result = await self.session.execute(
            _READ,
            {"user_id": self.user_id, "edition_id": edition_id, "digest": digest},
        )
        row = result.mappings().one_or_none()
        return dict(row) if row is not None else None

    async def list(self, *, edition_id: uuid.UUID) -> list[dict[str, object]]:
        result = await self.session.execute(
            _LIST, {"user_id": self.user_id, "edition_id": edition_id}
        )
        return [dict(row) for row in result.mappings().all()]
