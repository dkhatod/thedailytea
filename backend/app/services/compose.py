"""Edition composition (docs/composition.md §2, §6, §7; TASK-DK0003).

`ComposeService` is the I/O wrapper around the pure pipeline
(`app.composition.pipeline.select`). One `compose()` call is ONE transaction:

- `SELECT ... FOR UPDATE` on the profile row serialises composes of one paper
  (rule E: edition numbers are sequential and never reused),
- every section runs in layout order: feed match, claim pre-filter, `select()`
  (window, seen, duplicate, cap), rank, claim,
- the edition, its items, its cuts, the new seen rows and the advanced
  `next_compose_at` are written together; a failure rolls back everything
  (no half-written editions).

The service never commits: the caller (worker, tests) owns the transaction.
Determinism: `now` is injected once per compose and used everywhere.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.pipeline import (
    CutReason,
    ItemRef,
    SectionSpec,
    select,
)
from app.rankers import RankContext, get_ranker

logger = logging.getLogger("app.services.compose")

COMPOSER_VERSION = "1"

# Global per-edition ceiling (docs/composition.md §2 step 7): editions stay
# finite. Sections without a cap show everything eligible, up to this.
MAX_ITEMS_PER_EDITION = 200

# "Fresh" for the source snapshot: the source produced something within a day.
_FRESH_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class _Source:
    source_id: uuid.UUID
    name: str
    alias: str
    priority: int


@dataclass(frozen=True)
class _Candidate:
    """A pool candidate plus the snapshot fields cut rows need."""

    ref: ItemRef
    source_id: uuid.UUID
    title: str | None
    url: str | None


def _reason(code: str, **params: object) -> dict[str, object]:
    return {"kind": "rule", "code": code, "params": params}


def _jsonb(value: object) -> str:
    return json.dumps(value)


def compute_next_compose_at(schedule: dict, now: datetime) -> datetime | None:
    """The next slot of a stored schedule, in the owner's timezone.

    One function owns the computation (rule L): the composer and any future
    scheduler both call it. A bad timezone, a corrupt schedule or a slot that
    does not exist (DST gap) returns `None` — the caller records why and moves
    on. One bad paper must not stop every other paper's editions (principle 4:
    fail small).
    """
    try:
        days = {int(d) for d in schedule["days"]}
        if not 1 <= len(days) <= 7 or not days <= set(range(1, 8)):
            raise ValueError(f"bad days: {sorted(days)}")
        hour, minute = (int(p) for p in str(schedule["time"]).split(":"))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(f"bad time: {schedule['time']!r}")
        tz = ZoneInfo(str(schedule["timezone"]))
    except Exception:
        logger.warning("next_compose_at: skipping malformed schedule %r", schedule)
        return None

    # Seven look-ahead days always contain a slot: `days` has 1-7 entries.
    for offset in range(7):
        local_day = (now + timedelta(days=offset)).astimezone(tz).date()
        if local_day.isoweekday() not in days:
            continue
        slot = datetime.combine(local_day, datetime.min.time(), tzinfo=tz).replace(
            hour=hour, minute=minute
        )
        if slot > now:
            return slot
    return None


def _local_date(now: datetime, schedule: dict) -> date:
    """The edition's `local_date`: the owner's calendar day, UTC on failure."""
    try:
        tz = ZoneInfo(str(schedule["timezone"]))
    except Exception:
        return now.astimezone(UTC).date()
    return now.astimezone(tz).date()


class ComposeService:
    """Composes one edition for one paper. The session's transaction is the
    caller's; `compose()` writes everything and returns the edition id."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def compose(self, profile_id: uuid.UUID, *, now: datetime, trigger: str) -> uuid.UUID:
        session = self._session
        profile = await self._lock_profile(session, profile_id)
        user_id = profile["user_id"]
        layout = profile["layout"]
        schedule = profile["schedule"]

        sources = await self._load_sources(session, profile_id=profile_id, user_id=user_id)
        pool = await self._load_pool(
            session,
            profile_id=profile_id,
            user_id=user_id,
            source_ids=[s.source_id for s in sources],
        )
        seen_ids, seen_urls = await self._load_seen(session, profile_id=profile_id, user_id=user_id)
        source_priorities = {s.alias: s.priority for s in sources}

        edition_id = await self._insert_edition(
            session,
            profile=profile,
            sources=sources,
            pool=pool,
            now=now,
            trigger=trigger,
        )

        claimed: dict[uuid.UUID, str] = {}
        # Canonical URLs already included in an earlier section of THIS
        # edition. The pipeline's duplicate check is per-section; a twin from
        # another source that an earlier section included (and claimed) is a
        # cross-section duplicate and is cut here, itemised.
        included_urls: set[str] = set()
        window_cuts = 0
        seen_cuts = 0
        included_total = 0

        for section in layout.get("sections", []):
            key = section["key"]
            spec = SectionSpec(
                key=key,
                window=section.get("window", "24h"),
                repeat=bool(section.get("repeat", False)),
                cap=section.get("cap"),
            )
            # Claim pre-filter: included in an earlier section, cut here.
            # Items cut earlier (e.g. by a cap) are not claimed and stay
            # eligible (docs/composition.md §2 step 5).
            matched = self._feed_match(pool, section, sources)
            for cand in matched:
                if cand.ref.item_id in claimed:
                    await self._write_cut(
                        session,
                        edition_id=edition_id,
                        user_id=user_id,
                        section_key=key,
                        cand=cand,
                        reasons=(
                            _reason(
                                CutReason.CLAIMED_BY_SECTION,
                                claimed_by=claimed[cand.ref.item_id],
                            ),
                        ),
                    )
            candidates = [c.ref for c in matched if c.ref.item_id not in claimed]

            # Rank first so the cap drops the lowest-ranked survivors
            # (docs/composition.md §2: rank step 6, cap step 7).
            ranker = get_ranker(section.get("rank", "newest_first"))
            ctx = RankContext(
                section_key=key,
                now=now,
                profile_id=profile_id,
                source_priorities=source_priorities,
            )
            ranked = await ranker.rank(candidates, ctx)
            reasons_by_version = {r.item_version_id: r.reasons for r in ranked}
            by_version = {ref.item_version_id: ref for ref in candidates}
            ordered = [by_version[r.item_version_id] for r in ranked]

            if included_total >= MAX_ITEMS_PER_EDITION:
                selection = select(
                    section=spec,
                    pool=[],
                    seen=frozenset(),
                    seen_canonical_urls=frozenset(),
                    now=now,
                )
            else:
                selection = select(
                    section=spec,
                    pool=ordered,
                    seen=seen_ids,
                    seen_canonical_urls=seen_urls,
                    now=now,
                )

            window_cuts += selection.counters.window
            seen_cuts += selection.counters.seen
            included_total += len(selection.included)

            for cut in selection.cuts:
                # `cut.item_id` is the *item* (not version) id: find the
                # candidate whose ref matches, then its version id. Look up in
                # the full pool, not `matched`: a duplicate's twin may come
                # from a source this section does not feed on.
                matched_ref = next(r for r in ordered if r.item_id == cut.item_id)
                cand = next(c for c in pool if c.ref.item_version_id == matched_ref.item_version_id)
                await self._write_cut(
                    session,
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=key,
                    cand=cand,
                    reasons=(_reason(cut.code, **cut.params),),
                )

            final_included: list[ItemRef] = []
            for ref in selection.included:
                if ref.canonical_url is not None and ref.canonical_url in included_urls:
                    cand = next(
                        c for c in pool if c.ref.item_version_id == ref.item_version_id
                    )
                    await self._write_cut(
                        session,
                        edition_id=edition_id,
                        user_id=user_id,
                        section_key=key,
                        cand=cand,
                        reasons=(_reason(CutReason.DUPLICATE_OF, canonical_url=ref.canonical_url),),
                    )
                    continue
                final_included.append(ref)

            for position, ref in enumerate(final_included):
                reasons = (
                    _reason("matched_feed", alias=ref.source_alias),
                    _reason("within_window", window=spec.window),
                    _reason("unseen"),
                    *reasons_by_version[ref.item_version_id],
                )
                await self._write_item(
                    session,
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=key,
                    position=position,
                    ref=ref,
                    reasons=reasons,
                )
                claimed[ref.item_id] = key
                if ref.canonical_url is not None:
                    included_urls.add(ref.canonical_url)

            # `seen` stays the *historical* set: canonical dedup across sections
            # of this edition is the duplicate check's job (cut `duplicate_of`),
            # not the seen check's. Item identity is added so later sections
            # cannot re-include the same item by id.
            seen_ids = frozenset(seen_ids | {ref.item_id for ref in final_included})

        await self._write_seen_rows(
            session,
            profile_id=profile_id,
            user_id=user_id,
            edition_id=edition_id,
            pool=pool,
            claimed=claimed,
        )
        await self._set_counts(
            session, edition_id=edition_id, window_cuts=window_cuts, seen_cuts=seen_cuts
        )
        slot = compute_next_compose_at(schedule, now)
        if slot is not None:
            await session.execute(
                text("UPDATE profiles SET next_compose_at = :t WHERE id = :p"),
                {"t": slot, "p": profile_id},
            )
        else:
            logger.warning("next_compose_at: no slot for profile %s; leaving it unset", profile_id)
        return edition_id

    # --- Loads (all scoped by user_id) --------------------------------------

    async def _lock_profile(self, session: AsyncSession, profile_id: uuid.UUID) -> dict:
        row = await session.execute(
            text(
                "SELECT id, user_id, name, layout, schedule FROM profiles WHERE id = :p FOR UPDATE"
            ),
            {"p": profile_id},
        )
        record = row.mappings().first()
        if record is None:
            raise KeyError(f"profile not found: {profile_id}")
        return dict(record)

    async def _load_sources(
        self, session: AsyncSession, *, profile_id: uuid.UUID, user_id: uuid.UUID
    ) -> list[_Source]:
        rows = await session.execute(
            text(
                "SELECT ps.source_id, s.name, ps.alias, ps.priority"
                " FROM profile_sources ps JOIN sources s ON s.id = ps.source_id"
                " WHERE ps.profile_id = :p AND s.user_id = :u"
                "   AND s.enabled AND s.archived_at IS NULL AND NOT ps.muted"
                " ORDER BY ps.alias"
            ),
            {"p": profile_id, "u": user_id},
        )
        return [
            _Source(
                source_id=r["source_id"],
                name=r["name"],
                alias=r["alias"],
                priority=r["priority"],
            )
            for r in rows.mappings()
        ]

    async def _load_pool(
        self,
        session: AsyncSession,
        *,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        source_ids: list[uuid.UUID],
    ) -> list[_Candidate]:
        if not source_ids:
            return []
        rows = await session.execute(
            text(
                "SELECT DISTINCT ON (i.id)"
                " v.id, i.id AS item_id, v.canonical_url, v.published_at,"
                " i.created_at, v.type, v.title, v.url, v.fetched_at,"
                " ps.source_id, ps.alias"
                " FROM item_versions v"
                " JOIN items i ON i.id = v.item_id"
                " JOIN profile_sources ps ON ps.source_id = i.source_id AND ps.profile_id = :p"
                " WHERE i.user_id = :u AND ps.source_id = ANY(:ids)"
                " ORDER BY i.id, v.fetched_at DESC, v.id DESC"
            ),
            {"p": profile_id, "u": user_id, "ids": source_ids},
        )
        return [
            _Candidate(
                ref=ItemRef(
                    item_id=r["item_id"],
                    item_version_id=r["id"],
                    canonical_url=r["canonical_url"],
                    published_at=r["published_at"],
                    first_seen_at=r["created_at"],
                    source_alias=r["alias"],
                    kind=r["type"],
                ),
                source_id=r["source_id"],
                title=r["title"],
                url=r["url"],
            )
            for r in rows.mappings()
        ]

    async def _load_seen(
        self, session: AsyncSession, *, profile_id: uuid.UUID, user_id: uuid.UUID
    ) -> tuple[frozenset[uuid.UUID], frozenset[str]]:
        rows = await session.execute(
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

    # --- Per-section helpers --------------------------------------------------

    @staticmethod
    def _feed_match(
        pool: list[_Candidate], section: dict, sources: list[_Source]
    ) -> list[_Candidate]:
        """Step 1: the section's aliases plus tags, or all linked sources."""
        feed = section.get("feed") or {}
        aliases = set(feed.get("aliases") or [])
        tags = set(feed.get("tags") or [])
        types = set(section.get("types") or [])
        if not aliases and not tags:
            matched = list(pool)
        else:
            by_alias = {s.alias: s for s in sources}
            wanted = {
                cand.ref.source_alias
                for cand in pool
                if cand.ref.source_alias in aliases
                or (
                    cand.ref.source_alias in by_alias
                    and bool(set(by_alias[cand.ref.source_alias].name) & tags)
                )
            }
            matched = [cand for cand in pool if cand.ref.source_alias in wanted]
        if types:
            matched = [cand for cand in matched if cand.ref.kind in types]
        return matched

    async def _write_item(
        self,
        session: AsyncSession,
        *,
        edition_id: uuid.UUID,
        user_id: uuid.UUID,
        section_key: str,
        position: int,
        ref: ItemRef,
        reasons: tuple[dict[str, object], ...],
    ) -> None:
        await session.execute(
            text(
                "INSERT INTO edition_items"
                " (edition_id, section_key, position, item_version_id, display, reasons, user_id)"
                " VALUES (:e, :s, :pos, :v, '{}'::jsonb, :r, :u)"
            ),
            {
                "e": edition_id,
                "s": section_key,
                "pos": position,
                "v": ref.item_version_id,
                "r": _jsonb(reasons),
                "u": user_id,
            },
        )

    async def _write_cut(
        self,
        session: AsyncSession,
        *,
        edition_id: uuid.UUID,
        user_id: uuid.UUID,
        section_key: str,
        cand: _Candidate,
        reasons: tuple[dict[str, object], ...],
    ) -> None:
        await session.execute(
            text(
                "INSERT INTO edition_cuts"
                " (edition_id, section_key, item_version_id, source_id, title_snapshot,"
                "  url_snapshot, reasons, user_id)"
                " VALUES (:e, :s, :v, :src, :t, :u2, :r, :u)"
            ),
            {
                "e": edition_id,
                "s": section_key,
                "v": cand.ref.item_version_id,
                "src": cand.source_id,
                "t": cand.title,
                "u2": cand.url,
                "r": _jsonb(reasons),
                "u": user_id,
            },
        )

    async def _write_seen_rows(
        self,
        session: AsyncSession,
        *,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        edition_id: uuid.UUID,
        pool: list[_Candidate],
        claimed: dict[uuid.UUID, str],
    ) -> None:
        by_item = {cand.ref.item_id: cand for cand in pool}
        for item_id in claimed:
            cand = by_item[item_id]
            await session.execute(
                text(
                    "INSERT INTO profile_item_seen"
                    " (profile_id, item_id, first_edition_id, canonical_url,"
                    "  canonical_url_version, user_id)"
                    " VALUES (:p, :i, :e, :c, 1, :u)"
                    " ON CONFLICT (profile_id, item_id) DO NOTHING"
                ),
                {
                    "p": profile_id,
                    "i": item_id,
                    "e": edition_id,
                    "c": cand.ref.canonical_url,
                    "u": user_id,
                },
            )

    async def _set_counts(
        self,
        session: AsyncSession,
        *,
        edition_id: uuid.UUID,
        window_cuts: int,
        seen_cuts: int,
    ) -> None:
        # Counters live on the edition row; they are written before the caller
        # commits, so no `UPDATE` of a *stored* edition ever happens.
        await session.execute(
            text("UPDATE editions SET cut_window_count = :w, cut_seen_count = :s WHERE id = :e"),
            {"w": window_cuts, "s": seen_cuts, "e": edition_id},
        )

    async def _insert_edition(
        self,
        session: AsyncSession,
        *,
        profile: dict,
        sources: list[_Source],
        pool: list[_Candidate],
        now: datetime,
        trigger: str,
    ) -> uuid.UUID:
        profile_id = profile["id"]
        user_id = profile["user_id"]
        number = await session.scalar(
            text("SELECT COALESCE(MAX(number), 0) + 1 FROM editions WHERE profile_id = :p"),
            {"p": profile_id},
        )
        pool_by_source: dict[str, list[ItemRef]] = {}
        for cand in pool:
            pool_by_source.setdefault(cand.ref.source_alias, []).append(cand.ref)
        frozen_sources = {
            s.alias: {
                "source_id": str(s.source_id),
                "name": s.name,
                "priority": s.priority,
                "fresh": any(
                    r.clock >= now - _FRESH_WINDOW for r in pool_by_source.get(s.alias, [])
                ),
            }
            for s in sources
        }
        edition_id = await session.scalar(
            text(
                "INSERT INTO editions"
                " (profile_id, number, local_date, composed_at, trigger, status,"
                "  frozen_layout, frozen_sources, composer_version, user_id)"
                " VALUES (:p, :n, :d, :c, :t, 'ready', :l, :s, :cv, :u)"
                " RETURNING id"
            ),
            {
                "p": profile_id,
                "n": int(number),
                "d": _local_date(now, profile["schedule"]),
                "c": now,
                "t": trigger,
                "l": _jsonb(profile["layout"]),
                "s": _jsonb(frozen_sources),
                "cv": COMPOSER_VERSION,
                "u": user_id,
            },
        )
        return uuid.UUID(str(edition_id))
