"""The edition's writes: the row a compose publishes, its retry identity, its evidence.

Apart from the reads in `app.repositories.editions` (which also re-exports
`EditionWriteRepo`, so `from app.repositories.editions import EditionWriteRepo`
keeps working): this direction only inserts, and `editions` and `item_versions`
are append-only. JSONB columns accept Python dicts directly; no manual
`json.dumps`.

Nothing here commits: the caller owns the transaction. Every write is scoped by
`user_id`.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import edition_cuts, edition_items, editions


class EditionWriteRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_edition(
        self,
        *,
        edition_id: uuid.UUID,
        profile_id: uuid.UUID,
        number: int,
        local_date: date,
        composed_at: datetime,
        trigger: str,
        frozen_layout: Mapping[str, object],
        frozen_sources: Mapping[str, object],
        composer_version: str,
        user_id: uuid.UUID,
        notes: Sequence[Mapping[str, object]] | None = None,
        composer_plan: Mapping[str, object] | None = None,
        cut_window_count: int,
        cut_seen_count: int,
        page_count: int,
        scheduled_slot: datetime | None = None,
        plan_schema_version: int = 15,
        renderer_version: str = "page-plan/15",
        artifact_manifest: Mapping[str, object] | None = None,
        replay_recipe: Mapping[str, object] | None = None,
    ) -> uuid.UUID:
        """Insert the edition row the plan already named.

        The id comes from the caller so a plan and its write agree even though
        a plan can also be looked at without being written (a preview).
        Cut counters and layout geometry ride this insert: `editions` is
        append-only, so publication never UPDATEs the row it just wrote.
        """
        result = await self._session.execute(
            insert(editions)
            .values(
                id=edition_id,
                paper_id=profile_id,
                number=number,
                local_date=local_date,
                composed_at=composed_at,
                trigger=trigger,
                scheduled_slot=scheduled_slot,
                style_snapshot=frozen_layout,
                source_snapshot=frozen_sources,
                composition_plan=composer_plan or {},
                composition_version=composer_version,
                plan_schema_version=plan_schema_version,
                renderer_version=renderer_version,
                artifact_manifest=artifact_manifest or {},
                replay_recipe=dict(replay_recipe) if replay_recipe is not None else None,
                user_id=user_id,
                notes=list(notes) if notes else None,
                cut_window_count=cut_window_count,
                cut_seen_count=cut_seen_count,
                page_count=page_count,
            )
            .returning(editions.c.id)
        )
        return uuid.UUID(str(result.scalar_one()))

    async def find_publication(
        self, *, user_id: uuid.UUID, profile_id: uuid.UUID, request_key: str
    ) -> uuid.UUID | None:
        """The edition a previous attempt of this publication act produced.

        `publication_requests` is the retry identity (slice C): the worker
        passes ``job:<id>``, which survives a crash-and-reap rerun of the
        same job, so a retry after commit finds the prior edition here
        instead of printing a second issue.
        """
        found = await self._session.scalar(
            text(
                "SELECT edition_id FROM publication_requests"
                " WHERE user_id = :u AND paper_id = :p AND request_key = :k"
            ),
            {"u": user_id, "p": profile_id, "k": request_key},
        )
        return uuid.UUID(str(found)) if found is not None else None

    async def record_publication(
        self,
        *,
        user_id: uuid.UUID,
        profile_id: uuid.UUID,
        request_key: str,
        edition_id: uuid.UUID,
    ) -> None:
        """Bind this act's request key to its edition, in the same transaction."""
        await self._session.execute(
            text(
                "INSERT INTO publication_requests (user_id, paper_id, request_key, edition_id)"
                " VALUES (:u, :p, :k, :e)"
            ),
            {"u": user_id, "p": profile_id, "k": request_key, "e": edition_id},
        )

    async def record_qualifications(
        self,
        *,
        user_id: uuid.UUID,
        profile_id: uuid.UUID,
        edition_id: uuid.UUID,
        evidence_key: str,
        rows: Sequence[Mapping[str, object]],
    ) -> None:
        """Store this edition's qualification decisions and matches (slice B3).

        One decision per (paper, exact version, evidence fingerprint) for
        every version this edition printed or cut, with the structured
        reasons that row carries as its matches. Retrying this evaluation
        inserts nothing (`ON CONFLICT DO NOTHING` on the evidence key);
        changing only this paper's instructions mints a new fingerprint
        and therefore a new decision, leaving other papers' rows — and
        this paper's earlier rows — untouched and readable as-of then.
        Composite FKs prove each decision's version→item→source chain and
        each match's decision: a row from the wrong paper/source/version
        cannot be recorded at all.
        """
        if not evidence_key or not rows:
            return
        by_version: dict[uuid.UUID, list[Mapping[str, object]]] = {}
        for row in rows:
            vid = row.get("item_version_id")
            if not isinstance(vid, uuid.UUID) or vid in by_version:
                continue
            reasons = row.get("reasons")
            by_version[vid] = (
                [r for r in reasons if isinstance(r, Mapping) and r.get("kind") and r.get("code")]
                if isinstance(reasons, list)
                else []
            )
        if not by_version:
            return
        resolved_rows = await self._session.execute(
            text(
                "SELECT v.id AS item_version_id, v.item_id, i.source_id"
                " FROM item_versions v JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
                " WHERE v.id = ANY(:ids) AND v.user_id = :u"
            ),
            {"ids": list(by_version), "u": user_id},
        )
        resolved = {
            m["item_version_id"]: (m["item_id"], m["source_id"]) for m in resolved_rows.mappings()
        }
        decisions = [
            {
                "user_id": user_id,
                "paper_id": profile_id,
                "source_id": resolved[vid][1],
                "item_id": resolved[vid][0],
                "item_version_id": vid,
                "evidence_key": evidence_key,
                "edition_id": edition_id,
            }
            for vid in by_version
            if vid in resolved
        ]
        if not decisions:
            return
        await self._session.execute(
            text(
                "INSERT INTO qualifications (user_id, paper_id, source_id, item_id,"
                " item_version_id, evidence_key, edition_id)"
                " VALUES (:user_id, :paper_id, :source_id, :item_id, :item_version_id,"
                " :evidence_key, :edition_id)"
                " ON CONFLICT (user_id, paper_id, item_version_id, evidence_key) DO NOTHING"
            ),
            decisions,
        )
        stored = await self._session.execute(
            text(
                "SELECT id, item_version_id FROM qualifications"
                " WHERE user_id = :u AND paper_id = :p AND evidence_key = :k"
                " AND item_version_id = ANY(:ids)"
            ),
            {"u": user_id, "p": profile_id, "k": evidence_key, "ids": list(by_version)},
        )
        decision_ids = {m["item_version_id"]: m["id"] for m in stored.mappings()}
        matches: list[dict[str, object]] = []
        for vid, reasons in by_version.items():
            qid = decision_ids.get(vid)
            if qid is None:
                continue
            seen_rules: set[str] = set()
            for reason in reasons:
                rule_key = f"{reason['kind']}:{reason['code']}"
                if rule_key in seen_rules:
                    continue
                seen_rules.add(rule_key)
                matches.append(
                    {
                        "user_id": user_id,
                        "qualification_id": qid,
                        "rule_key": rule_key,
                        "reason": json.dumps(reason, default=str),
                    }
                )
        if matches:
            await self._session.execute(
                text(
                    "INSERT INTO qualification_matches"
                    " (user_id, qualification_id, rule_key, reason)"
                    " VALUES (:user_id, :qualification_id, :rule_key, CAST(:reason AS jsonb))"
                    " ON CONFLICT (qualification_id, rule_key) DO NOTHING"
                ),
                matches,
            )

    async def add_items(self, rows: Sequence[Mapping[str, object]]) -> None:
        """One executemany for every included item of the edition."""
        if rows:
            await self._session.execute(insert(edition_items), rows)

    async def add_cuts(self, rows: Sequence[Mapping[str, object]]) -> None:
        """One executemany for every cut row of the edition."""
        if rows:
            await self._session.execute(insert(edition_cuts), rows)
