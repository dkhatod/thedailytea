"""Edition repositories (docs/data-model.md invariants; TASK-DK0003 review).

Persistence for the edition engine and its API, split by direction:
`EditionReadRepo` is the compose loads (whose `FOR UPDATE` and `DISTINCT ON`
read best as raw SQL) and the API list query; `EditionWriteRepo` is the compose's
writes, all Core `insert()` with executemany. JSONB columns accept
Python dicts directly; no manual `json.dumps`.

Nothing here commits: the caller owns the transaction. Every read is scoped by
`user_id`; another user's row is simply not found (404, never 403).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import RowMapping, distinct, func, select, text, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.itemtime import is_current, parse_event_time
from app.composition.paywall import Tally, Verdict, classify, verdict
from app.composition.pipeline import ItemRef
from app.models import edition_cuts, edition_items, editions, profile_item_seen
from app.repositories.edition_sources import Source


@dataclass(frozen=True)
class PoolRead:
    """The pool, and what the paywall gate refused on the way in.

    `candidates` is the **printable** supply: an item whose stored body is not
    the whole post is not in it (docs/adr/0070). The gate lives here rather than
    in a selection step because four passes read the pool independently
    (`select`, the archive fill, the hand-back, the sketch), and one of them
    forgetting the rule would print half a story.

    `refused` is what the gate turned away, kept for their **counts** only:
    selection scopes them to a section (its feed, its window, the seen set), so
    the preview can say why that section is short. Nothing may place one; they
    are not candidates, and `candidates` is the only supply a placement reads.

    `refused_counts` is the same set tallied by source alias. The edition
    freezes it into its source snapshot, which is an audit fact about the store
    ("this source holds N items the paper will not print"), not a claim about any
    one section.
    """

    candidates: list[PoolCandidate]
    refused: list[PoolCandidate]
    refused_counts: dict[str, dict[str, int]]


_PROFILE_SQL = "SELECT id, user_id, name, layout, schedule, composer FROM profiles WHERE id = :p"
_PROFILE_SQL_LOCKED = f"{_PROFILE_SQL} FOR UPDATE"


@dataclass(frozen=True)
class Profile:
    """The profile row as the composer needs it, locked."""

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    layout: dict[str, object]
    schedule: dict[str, object]
    composer: str = "curated"  # which engine composes this paper (ADR-0088 am.09 step 1)


@dataclass(frozen=True)
class PoolCandidate:
    """A pool candidate plus the snapshot fields cut rows need."""

    ref: ItemRef
    source_id: uuid.UUID
    title: str | None
    url: str | None
    # The item version's payload. The layout solve measures the text it holds;
    # it is never stored in the edition.
    payload: dict[str, object]
    # The item's type, which names its default look (ADR-0039 §6). A caller
    # that builds a candidate by hand (a test of selection) need not name one.
    item_type: str = "article"


class EditionReadRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def lock_profile(self, profile_id: uuid.UUID) -> Profile:
        """The profile row, locked (`FOR UPDATE`): serialises composes of one
        paper, so edition numbers stay sequential and never reused."""
        return await self._profile(profile_id, for_update=True)

    async def read_profile(self, profile_id: uuid.UUID) -> Profile:
        """The profile row without a lock: a preview must not serialise behind
        a compose and must not hold a row lock while it draws."""
        return await self._profile(profile_id, for_update=False)

    async def _profile(self, profile_id: uuid.UUID, *, for_update: bool) -> Profile:
        statement = _PROFILE_SQL_LOCKED if for_update else _PROFILE_SQL
        row = await self._session.execute(text(statement), {"p": profile_id})
        record = row.mappings().first()
        if record is None:
            raise KeyError(f"profile not found: {profile_id}")
        return Profile(
            id=record["id"],
            user_id=record["user_id"],
            name=record["name"],
            layout=record["layout"],
            schedule=record["schedule"],
            composer=record["composer"],
        )

    async def next_edition_number(self, profile_id: uuid.UUID) -> int:
        """The next sequential edition number (rule E: never reused)."""
        number = await self._session.scalar(
            text("SELECT COALESCE(MAX(number), 0) + 1 FROM editions WHERE profile_id = :p"),
            {"p": profile_id},
        )
        return int(number)

    async def load_sources(self, *, profile_id: uuid.UUID, user_id: uuid.UUID) -> list[Source]:
        rows = await self._session.execute(
            text(
                "SELECT ps.source_id, s.name, s.stated_name, ps.alias, ps.priority, s.tags,"
                " ps.desk, ps.treatment"
                " FROM profile_sources ps JOIN sources s ON s.id = ps.source_id"
                " WHERE ps.profile_id = :p AND ps.user_id = :u AND s.user_id = :u"
                "   AND s.enabled AND s.archived_at IS NULL AND NOT ps.muted"
                " ORDER BY ps.alias"
            ),
            {"p": profile_id, "u": user_id},
        )
        return [
            Source(
                source_id=r["source_id"],
                name=r["name"],
                stated_name=r["stated_name"],
                alias=r["alias"],
                priority=r["priority"],
                tags=tuple(r["tags"] or ()),
                desk=r["desk"],
                treatment=r["treatment"],
            )
            for r in rows.mappings()
        ]

    async def load_pool(
        self,
        *,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        source_ids: list[uuid.UUID],
        now: datetime,
    ) -> PoolRead:
        """The current candidate pool: the latest version of each item.

        An item whose own time axis is well past (an event that happened) is
        not in the pool: re-fetched listings would otherwise re-surface it
        forever. The rule is the composition layer's
        (`app.composition.itemtime`, ADR-0037), applied here so no SQL string
        owns a domain constant or a JSON payload's meaning. `now` is the
        composer's injected clock, never `now()`.

        An item whose body the paper cannot prove is whole is not in the pool
        either, for the same reason: `app.composition.paywall` owns that rule,
        and this read is the one place it is applied (docs/adr/0070).
        """
        if not source_ids:
            return PoolRead([], [], {})
        rows = await self._session.execute(
            text(
                "SELECT DISTINCT ON (i.id)"
                " v.id, i.id AS item_id, v.canonical_url, v.published_at,"
                " i.created_at, v.type, v.title, v.url, v.fetched_at, v.payload,"
                " ps.source_id, ps.alias"
                " FROM item_versions v"
                " JOIN items i ON i.id = v.item_id"
                " JOIN profile_sources ps ON ps.source_id = i.source_id AND ps.profile_id = :p"
                " WHERE i.user_id = :u AND ps.source_id = ANY(:ids)"
                " ORDER BY i.id, v.revision DESC"
            ),
            {"p": profile_id, "u": user_id, "ids": source_ids},
        )
        pool: list[PoolCandidate] = []
        refused: list[PoolCandidate] = []
        tallies: dict[str, Tally] = {}
        for r in rows.mappings():
            payload = r["payload"] if isinstance(r["payload"], dict) else {}
            event_at = parse_event_time(r["type"], payload)
            if not is_current(r["type"], event_at, now):
                continue
            # Only an item that makes a claim is tallied, so a source with no
            # paywalled type keeps an unchanged snapshot.
            facts = classify(payload)
            if facts is not None:
                tallies.setdefault(r["alias"], Tally()).add(verdict(facts))
            candidate = PoolCandidate(
                ref=ItemRef(
                    item_id=r["item_id"],
                    item_version_id=r["id"],
                    canonical_url=r["canonical_url"],
                    published_at=r["published_at"],
                    first_seen_at=r["created_at"],
                    source_alias=r["alias"],
                    kind=r["type"],
                    event_at=event_at,
                ),
                source_id=r["source_id"],
                item_type=r["type"],
                title=r["title"],
                url=r["url"],
                payload=payload,
            )
            if verdict(facts) is not Verdict.PRINTABLE:
                refused.append(candidate)
                continue
            pool.append(candidate)
        counts = {alias: tally.to_json() for alias, tally in tallies.items() if tally}
        return PoolRead(pool, refused, counts)

    async def load_seen(
        self, *, profile_id: uuid.UUID, user_id: uuid.UUID
    ) -> tuple[frozenset[uuid.UUID], frozenset[str]]:
        rows = await self._session.execute(
            text(
                "SELECT item_id, canonical_url FROM profile_item_seen"
                " WHERE profile_id = :p AND user_id = :u"
            ),
            {"p": profile_id, "u": user_id},
        )
        seen_rows = rows.mappings().all()
        ids = frozenset(r["item_id"] for r in seen_rows)
        urls = frozenset(r["canonical_url"] for r in seen_rows if r["canonical_url"])
        return ids, urls

    async def list_for_profile(
        self,
        *,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        limit: int,
        cursor: tuple[datetime, uuid.UUID] | None,
    ) -> list[RowMapping]:
        """One page of the editions list, newest first (keyset cursor)."""
        item_count = (
            select(func.count(distinct(edition_items.c.item_version_id)))
            .where(edition_items.c.edition_id == editions.c.id)
            .correlate(editions)
            .scalar_subquery()
        )
        cut_count = (
            select(func.count())
            .where(edition_cuts.c.edition_id == editions.c.id)
            .correlate(editions)
            .scalar_subquery()
        )
        stmt = (
            select(
                editions.c.id,
                editions.c.number,
                editions.c.composed_at,
                editions.c.status,
                item_count.label("item_count"),
                editions.c.cut_window_count,
                editions.c.cut_seen_count,
                cut_count.label("cut_count"),
            )
            .where(
                editions.c.profile_id == profile_id,
                editions.c.user_id == user_id,
            )
            .order_by(editions.c.composed_at.desc(), editions.c.id.desc())
            .limit(limit)
        )
        if cursor is not None:
            composed_at, last_id = cursor
            stmt = stmt.where(
                tuple_(editions.c.composed_at, editions.c.id) < tuple_(composed_at, last_id)
            )
        return list((await self._session.execute(stmt)).mappings())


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
        composer_reasons: Sequence[Mapping[str, object]] | None = None,
        cut_window_count: int,
        cut_seen_count: int,
        page_count: int,
        geometry: Mapping[str, object],
        type_spec: Mapping[str, object],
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
                profile_id=profile_id,
                number=number,
                local_date=local_date,
                composed_at=composed_at,
                trigger=trigger,
                status="ready",
                frozen_layout=frozen_layout,
                frozen_sources=frozen_sources,
                composer_version=composer_version,
                user_id=user_id,
                notes=list(notes) if notes else None,
                composer_plan=composer_plan,
                composer_reasons=list(composer_reasons) if composer_reasons else None,
                cut_window_count=cut_window_count,
                cut_seen_count=cut_seen_count,
                page_count=page_count,
                geometry=geometry,
                type_spec=type_spec,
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
                " WHERE user_id = :u AND profile_id = :p AND request_key = :k"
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
                "INSERT INTO publication_requests (user_id, profile_id, request_key, edition_id)"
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
            m["item_version_id"]: (m["item_id"], m["source_id"])
            for m in resolved_rows.mappings()
        }
        decisions = [
            {
                "user_id": user_id,
                "profile_id": profile_id,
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
                "INSERT INTO qualifications (user_id, profile_id, source_id, item_id,"
                " item_version_id, evidence_key, edition_id)"
                " VALUES (:user_id, :profile_id, :source_id, :item_id, :item_version_id,"
                " :evidence_key, :edition_id)"
                " ON CONFLICT (user_id, profile_id, item_version_id, evidence_key) DO NOTHING"
            ),
            decisions,
        )
        stored = await self._session.execute(
            text(
                "SELECT id, item_version_id FROM qualifications"
                " WHERE user_id = :u AND profile_id = :p AND evidence_key = :k"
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

    async def mark_seen(self, rows: Sequence[Mapping[str, object]]) -> None:
        """Seen rows are idempotent per (profile, item): the PK carries it."""
        if not rows:
            return
        stmt = insert(profile_item_seen).on_conflict_do_nothing(
            index_elements=[profile_item_seen.c.profile_id, profile_item_seen.c.item_id]
        )
        await self._session.execute(stmt, rows)

    async def set_next_compose_at(self, *, profile_id: uuid.UUID, slot: datetime) -> None:
        updated = await self._session.scalar(
            text("UPDATE profiles SET next_compose_at = :t WHERE id = :p RETURNING 1"),
            {"t": slot, "p": profile_id},
        )
        if updated is None:
            raise KeyError(f"profile not found: {profile_id}")
