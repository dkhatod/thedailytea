"""Reading qualification evidence back: as-of answers, per paper (slice B3).

`as_of` returns, per exact version, the latest decision this paper made
at or before an instant — matches included — so "matched then" survives
later instruction changes and "matched now" is a different question with
a different answer. A version with no decision at or before the instant
is absent from the result: unknown, never guessed from current settings.
Every read is user-scoped; another reader's paper answers empty.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class QualificationView:
    """One stored decision: its fingerprint, when, and the rules that matched."""

    qualification_id: uuid.UUID
    evidence_key: str
    decided_at: datetime
    edition_id: uuid.UUID | None
    matches: tuple[Mapping[str, object], ...] = field(default_factory=tuple)

    def rule_keys(self) -> tuple[str, ...]:
        return tuple(
            f"{m.get('kind')}:{m.get('code')}" for m in self.matches if isinstance(m, Mapping)
        )


class QualificationRepo(BaseRepository):
    """Qualification evidence reads for one reader."""

    async def _with_matches(
        self, rows: Sequence[RowMapping]
    ) -> dict[uuid.UUID, QualificationView]:
        if not rows:
            return {}
        ids = [r["id"] for r in rows]
        match_rows = await self._session.execute(
            text(
                "SELECT qualification_id, reason FROM qualification_matches"
                " WHERE user_id = :u AND qualification_id = ANY(:ids)"
                " ORDER BY rule_key"
            ),
            {"u": self.user_id, "ids": ids},
        )
        matches: dict[uuid.UUID, list[Mapping[str, object]]] = {}
        for m in match_rows.mappings():
            matches.setdefault(m["qualification_id"], []).append(m["reason"])
        return {
            r["item_version_id"]: QualificationView(
                qualification_id=r["id"],
                evidence_key=str(r["evidence_key"]),
                decided_at=r["decided_at"],
                edition_id=r["edition_id"],
                matches=tuple(matches.get(r["id"], [])),
            )
            for r in rows
        }

    async def as_of(
        self,
        *,
        profile_id: uuid.UUID,
        item_version_ids: Sequence[uuid.UUID],
        at: datetime,
    ) -> dict[uuid.UUID, QualificationView]:
        """The latest decision per version at or before `at`, for this paper."""
        if not item_version_ids:
            return {}
        rows = await self._session.execute(
            text(
                "SELECT DISTINCT ON (item_version_id)"
                " id, item_version_id, evidence_key, decided_at, edition_id"
                " FROM qualifications"
                " WHERE user_id = :u AND profile_id = :p"
                " AND item_version_id = ANY(:ids) AND decided_at <= :at"
                " ORDER BY item_version_id, decided_at DESC, evidence_key DESC"
            ),
            {"u": self.user_id, "p": profile_id, "ids": list(item_version_ids), "at": at},
        )
        return await self._with_matches(list(rows.mappings()))

    async def history(
        self, *, profile_id: uuid.UUID, item_version_id: uuid.UUID
    ) -> list[QualificationView]:
        """Every decision this paper made about one version, oldest first."""
        rows = await self._session.execute(
            text(
                "SELECT id, evidence_key, decided_at, edition_id FROM qualifications"
                " WHERE user_id = :u AND profile_id = :p AND item_version_id = :v"
                " ORDER BY decided_at, evidence_key"
            ),
            {"u": self.user_id, "p": profile_id, "v": item_version_id},
        )
        records = list(rows.mappings())
        if not records:
            return []
        match_rows = await self._session.execute(
            text(
                "SELECT qualification_id, reason FROM qualification_matches"
                " WHERE user_id = :u AND qualification_id = ANY(:ids) ORDER BY rule_key"
            ),
            {"u": self.user_id, "ids": [r["id"] for r in records]},
        )
        matches: dict[uuid.UUID, list[Mapping[str, object]]] = {}
        for m in match_rows.mappings():
            matches.setdefault(m["qualification_id"], []).append(m["reason"])
        return [
            QualificationView(
                qualification_id=r["id"],
                evidence_key=str(r["evidence_key"]),
                decided_at=r["decided_at"],
                edition_id=r["edition_id"],
                matches=tuple(matches.get(r["id"], [])),
            )
            for r in records
        ]
