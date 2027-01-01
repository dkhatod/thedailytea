"""The Library: every source of one account, and a paper's settings on each.

The owner's decision (plan §8.0, "Settings at scale") splits one account into
two surfaces:

- **The Library** is account level. It holds every live source the reader
  follows, whichever paper uses it, and it answers the browse view: search, the
  filter chips (desk, kind, bundle, changed, failing, quiet, in paper), a
  summary of the same set, and bulk edits.
- **A paper's settings** stay lean. The reader states a desk, a treatment or a
  mute on *the paper's link* to a source (`profile_sources`), so the same source
  can be featured in one paper and listed in another (ADR-0092 amendment).

**Nothing here reads across users.** Every statement filters by `user_id` on
both the source and its link, so another reader's source is simply not found.
`user_id` is on every table statement below, including the aggregate subqueries.

**Scales to 10,000 sources.** The page is a keyset over `(lower(name), id)`:
`sources_user_name_idx` makes the page an index scan with limit pushdown and a
scalar count in the same statement keeps the remaining total exact. The
"quiet" filter and the "last produced" column read `items_source_created_idx`
as one backward index probe per source. `backend/tests/test_library_scale_db.py`
seeds 5,001 sources without planner statistics and pins the index-lookup walk.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError

#: The reader's plain words in settings v3, stored as codes.
TREATMENTS = ("always_feature", "list_only")

#: A source that produced no new item in this long reads as quiet on the chip.
QUIET_DAYS = 90

#: A filter value that is not given. Distinct from `None`, which is a real
#: desk ("no stated desk: the paper decides") and a real treatment.
UNSET: object = object()

_EMPTY_ID = uuid.UUID(int=0)


@dataclass(frozen=True)
class LibraryFilters:
    """The Library's search and chips. One shape for the page and the summary."""

    q: str = ""
    paper_id: uuid.UUID | None = None
    desk: str | None = None
    kind: str | None = None
    bundle: str | None = None
    changed: bool = False
    failing: bool = False
    quiet: bool = False
    in_paper: bool = False

    def fingerprint(self) -> dict[str, object]:
        """The filter set a cursor belongs to; a cursor never crosses filters."""
        return {
            "q": self.q,
            "paper": str(self.paper_id) if self.paper_id else "",
            "desk": self.desk or "",
            "kind": self.kind or "",
            "bundle": self.bundle or "",
            "changed": self.changed,
            "failing": self.failing,
            "quiet": self.quiet,
            "in_paper": self.in_paper,
        }


@dataclass(frozen=True)
class LibrarySource:
    """One row of the Library: account facts, plus this paper's choices."""

    id: uuid.UUID
    name: str
    plugin_id: str
    kinds: list[str]
    tags: list[str]
    url: str | None
    health: str
    alias: str | None
    in_paper: bool
    desk: str | None
    treatment: str | None
    muted: bool
    changed: bool
    failing: bool
    quiet: bool
    last_item_at: datetime | None


@dataclass(frozen=True)
class LibraryPage:
    items: list[LibrarySource]
    total: int


@dataclass(frozen=True)
class PaperSource:
    """A paper's link to one source, after a change."""

    source_id: uuid.UUID
    paper_id: uuid.UUID
    alias: str
    desk: str | None
    treatment: str | None
    muted: bool


@dataclass(frozen=True)
class Count:
    key: str | None
    count: int


@dataclass(frozen=True)
class LibrarySummary:
    """The browse view's numbers. They describe the whole set, not one page."""

    total: int
    in_paper: int
    changed: int
    failing: int
    quiet: int
    by_desk: list[Count]
    by_kind: list[Count]


_JOINS = (
    " LEFT JOIN LATERAL (SELECT * FROM paper_sources ps WHERE ps.paper_id = :paper_id"
    "   AND ps.source_id = s.id AND ps.user_id = s.user_id LIMIT 1) ps ON true"
    " LEFT JOIN source_state st ON st.source_id = s.id AND st.user_id = s.user_id"
    " LEFT JOIN plugins p ON p.id = s.plugin_id"
    " LEFT JOIN LATERAL ("
    "   SELECT coalesce("
    "     array_agg(DISTINCT split_part(e, '@', 1)), '{}'::text[]"
    "   ) AS kinds"
    "   FROM jsonb_array_elements_text("
    "     coalesce(p.manifest -> 'produces', '[]'::jsonb)"
    "   ) e"
    " ) k ON true"
    " LEFT JOIN LATERAL ("
    "   SELECT max(i.created_at) AS last_at FROM items i"
    "   WHERE i.source_id = s.id AND i.user_id = s.user_id"
    " ) li ON true"
)
_FROM = " FROM sources s" + _JOINS
_FIELDS = (
    "s.id, s.plugin_id, s.name, s.config -> 'url' AS url, s.tags,"
    " coalesce(st.health, 'unknown') AS health,"
    " ps.alias, ps.section_key AS desk, ps.treatment, coalesce(ps.muted, false) AS muted,"
    " (ps.source_id IS NOT NULL) AS in_paper,"
    " (ps.section_key IS NOT NULL OR ps.treatment IS NOT NULL) AS changed,"
    " coalesce(st.health, 'unknown') IN ('failed', 'degraded') AS failing,"
    " coalesce(li.last_at IS NULL OR li.last_at < now()"
    "   - make_interval(days => :quiet_days), true) AS quiet,"
    " li.last_at, coalesce(k.kinds, '{}'::text[]) AS kinds"
)
_FILTERS = (
    " AND (NOT :has_q OR ("
    "   strpos(lower(s.name), lower(:q)) > 0"
    "   OR strpos(lower(coalesce(s.config ->> 'url', '')), lower(:q)) > 0"
    "   OR strpos(lower(coalesce(("
    "     SELECT ps.alias FROM paper_sources ps"
    "     WHERE ps.paper_id = :paper_id AND ps.source_id = s.id"
    "     AND ps.user_id = s.user_id LIMIT 1), '')), lower(:q)) > 0"
    "   OR EXISTS ("
    "     SELECT 1 FROM unnest(s.tags) t WHERE strpos(lower(t), lower(:q)) > 0"
    "   )))"
    " AND (NOT :has_desk OR EXISTS ("
    "   SELECT 1 FROM paper_sources ps"
    "   WHERE ps.paper_id = :paper_id AND ps.source_id = s.id"
    "   AND ps.user_id = s.user_id AND ps.section_key = :desk"
    " ))"
    " AND (NOT :has_kind OR EXISTS ("
    "   SELECT 1 FROM plugins p"
    "   CROSS JOIN LATERAL jsonb_array_elements_text("
    "     coalesce(p.manifest -> 'produces', '[]'::jsonb)"
    "   ) e"
    "   WHERE p.id = s.plugin_id AND :kind = split_part(e, '@', 1)"
    " ))"
    " AND (NOT :has_bundle OR EXISTS ("
    "   SELECT 1 FROM unnest(s.tags) b WHERE lower(b) = lower(:bundle)"
    " ))"
    " AND (NOT :changed OR EXISTS ("
    "   SELECT 1 FROM paper_sources ps"
    "   WHERE ps.paper_id = :paper_id AND ps.source_id = s.id"
    "   AND ps.user_id = s.user_id"
    "   AND (ps.section_key IS NOT NULL OR ps.treatment IS NOT NULL)"
    " ))"
    " AND (NOT :in_paper OR EXISTS ("
    "   SELECT 1 FROM paper_sources ps"
    "   WHERE ps.paper_id = :paper_id AND ps.source_id = s.id"
    "   AND ps.user_id = s.user_id"
    " ))"
    " AND (NOT :failing OR EXISTS ("
    "   SELECT 1 FROM source_state st"
    "   WHERE st.source_id = s.id AND st.user_id = s.user_id"
    "   AND st.health IN ('failed', 'degraded')"
    " ))"
    " AND (NOT :quiet OR NOT EXISTS ("
    "   SELECT 1 FROM items i"
    "   WHERE i.source_id = s.id AND i.user_id = s.user_id"
    "   AND i.created_at >= now() - make_interval(days => :quiet_days)"
    " ))"
)
_PAGE = (
    "SELECT " + _FIELDS + ","  # noqa: S608
    " (SELECT count(*) FROM sources s"
    " WHERE s.user_id = :user_id AND s.removed_at IS NULL"
    + _FILTERS
    + " AND (lower(s.name), s.id) > (:after_name, :after_id)) AS total"
    " FROM papers own"
    " LEFT JOIN LATERAL ("
    "   SELECT s.id, lower(s.name) AS sort_name FROM sources s"
    "   WHERE s.user_id = :user_id AND s.removed_at IS NULL"
    + _FILTERS
    + "   AND lower(s.name) >= :after_name"
    "   AND (lower(s.name), s.id) > (:after_name, :after_id)"
    "   ORDER BY lower(s.name), s.id LIMIT :limit"
    " ) pg ON true"
    " LEFT JOIN sources s ON s.id = pg.id"
    + _JOINS
    + " WHERE own.id = :paper_id AND own.user_id = :user_id"
    " AND own.archived_at IS NULL"
    " ORDER BY pg.sort_name, pg.id"
)

_TOTALS = (
    "SELECT count(*) AS total,"
    " count(*) FILTER (WHERE ps.source_id IS NOT NULL) AS in_paper,"
    " count(*) FILTER ("
    "   WHERE ps.section_key IS NOT NULL OR ps.treatment IS NOT NULL) AS changed,"
    " count(*) FILTER ("
    "   WHERE coalesce(st.health, 'unknown') IN ('failed', 'degraded')) AS failing,"
    " count(*) FILTER (WHERE li.last_at IS NULL OR li.last_at < now()"
    "   - make_interval(days => :quiet_days)) AS quiet"
    + _FROM
    + " WHERE s.user_id = :user_id AND s.removed_at IS NULL"
)

_DESKS = (
    "SELECT ps.section_key AS key, count(*) AS count"
    + _FROM
    + " WHERE s.user_id = :user_id AND s.removed_at IS NULL"
    " AND ps.source_id IS NOT NULL"
    " GROUP BY ps.section_key ORDER BY ps.section_key NULLS LAST"
)

_KINDS = (
    "SELECT e AS key, count(*) AS count"
    + _FROM
    + " CROSS JOIN LATERAL unnest(coalesce(k.kinds, '{}'::text[])) e"
    " WHERE s.user_id = :user_id AND s.removed_at IS NULL"
    " GROUP BY e ORDER BY count(*) DESC, e"
)

# `set_*` say which field the reader stated; an unstated field keeps its value,
# so a PATCH of one field never clears the others (`None` does clear a field).
_UPDATE_LINKS = (
    "UPDATE paper_sources"
    " SET section_key = CASE WHEN :set_desk THEN CAST(:desk AS text) ELSE section_key END,"
    " treatment = CASE WHEN :set_treatment THEN CAST(:treatment AS text)"
    "   ELSE treatment END,"
    " muted = CASE WHEN :set_muted THEN CAST(:muted AS boolean) ELSE muted END"
    " WHERE user_id = :user_id AND paper_id = :paper_id"
    " AND source_id = ANY(CAST(:ids AS uuid[]))"
)

_DELETE_LINKS = (
    "DELETE FROM paper_sources"
    " WHERE user_id = :user_id AND paper_id = :paper_id"
    " AND source_id = ANY(CAST(:ids AS uuid[]))"
)

_ONE_LINK = (
    "SELECT ps.source_id, ps.paper_id, ps.alias,"
    " ps.section_key AS desk, ps.treatment, ps.muted"
    " FROM paper_sources ps"
    " WHERE ps.user_id = :user_id AND ps.paper_id = :paper_id"
    " AND ps.source_id = :source_id"
)


class LibraryRepository(BaseRepository):
    def __init__(self, session: AsyncSession, *, user_id: uuid.UUID) -> None:
        super().__init__(session, user_id=user_id)

    # --- Reads ---------------------------------------------------------------

    async def page(
        self,
        filters: LibraryFilters,
        *,
        after_name: str,
        after_id: uuid.UUID,
        limit: int,
    ) -> LibraryPage:
        """One keyset page, newest-none: `(lower(name), id)` ascending."""
        rows = await self._session.execute(
            text(_PAGE),
            {
                **_filter_params(filters),
                "user_id": self.user_id,
                "quiet_days": QUIET_DAYS,
                "after_name": after_name,
                "after_id": after_id,
                "limit": limit,
            },
        )
        records = rows.mappings().all()
        if not records:
            raise NotFoundError("paper")
        if records[0]["id"] is None:
            return LibraryPage(items=[], total=records[0]["total"])
        return LibraryPage(items=[_source(r) for r in records], total=records[0]["total"])

    async def summary(self, filters: LibraryFilters) -> LibrarySummary:
        """The browse view's counts over the whole set, not one page."""
        params = {**_filter_params(filters), "user_id": self.user_id, "quiet_days": QUIET_DAYS}
        totals = (await self._session.execute(text(_TOTALS), params)).mappings().one()
        by_desk = await self._counts(_DESKS, params) if filters.paper_id else []
        by_kind = await self._counts(_KINDS, params)
        return LibrarySummary(
            total=totals["total"],
            in_paper=totals["in_paper"],
            changed=totals["changed"],
            failing=totals["failing"],
            quiet=totals["quiet"],
            by_desk=by_desk,
            by_kind=by_kind,
        )

    async def link(self, *, profile_id: uuid.UUID, source_id: uuid.UUID) -> PaperSource:
        """One paper's link, or `NotFoundError` for a source it does not hold."""
        row = await self._session.execute(
            text(_ONE_LINK),
            {"user_id": self.user_id, "paper_id": profile_id, "source_id": source_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("source")
        return _link(record)

    # --- Writes --------------------------------------------------------------

    async def update_links(
        self,
        *,
        profile_id: uuid.UUID,
        source_ids: list[uuid.UUID],
        desk: object = UNSET,
        treatment: object = UNSET,
        muted: object = UNSET,
    ) -> int:
        """Change the paper's choices on these sources; returns the count."""
        if desk is UNSET and treatment is UNSET and muted is UNSET:
            return 0
        await self.lock_profile(profile_id)
        params: dict[str, object] = {
            "user_id": self.user_id,
            "paper_id": profile_id,
            "ids": source_ids,
            "set_desk": desk is not UNSET,
            "set_treatment": treatment is not UNSET,
            "set_muted": muted is not UNSET,
            "desk": None if desk is UNSET else desk,
            "treatment": None if treatment is UNSET else treatment,
            "muted": None if muted is UNSET else muted,
        }
        return rowcount(await self._session.execute(text(_UPDATE_LINKS), params))

    async def remove_links(self, *, profile_id: uuid.UUID, source_ids: list[uuid.UUID]) -> int:
        """Remove these sources from one paper; the sources stay in the account.

        Closes the open follow episodes in the same transaction (slice B2):
        after commit, the paper's following history still answers who it
        followed when, even though the links themselves are gone.
        """
        await self.lock_profile(profile_id)
        return rowcount(
            await self._session.execute(
                text(_DELETE_LINKS),
                {"user_id": self.user_id, "paper_id": profile_id, "ids": source_ids},
            )
        )

    # --- Internals -----------------------------------------------------------

    async def _counts(self, statement: str, params: dict[str, object]) -> list[Count]:
        rows = await self._session.execute(text(statement), params)
        return [Count(key=r["key"], count=r["count"]) for r in rows.mappings()]


def _filter_params(filters: LibraryFilters) -> dict[str, object]:
    """Every filter's value and its on/off flag, for `_FILTERS`."""
    return {
        "paper_id": filters.paper_id,
        "q": filters.q,
        "has_q": bool(filters.q),
        "desk": filters.desk,
        "has_desk": filters.desk is not None,
        "kind": filters.kind,
        "has_kind": filters.kind is not None,
        "bundle": filters.bundle,
        "has_bundle": filters.bundle is not None,
        "changed": filters.changed,
        "failing": filters.failing,
        "quiet": filters.quiet,
        "in_paper": filters.in_paper,
    }


def _source(record: RowMapping) -> LibrarySource:
    url = record["url"]
    return LibrarySource(
        id=record["id"],
        name=record["name"],
        plugin_id=record["plugin_id"],
        kinds=list(record["kinds"]),
        tags=list(record["tags"]),
        url=url if isinstance(url, str) else None,
        health=record["health"],
        alias=record["alias"],
        in_paper=record["in_paper"],
        desk=record["desk"],
        treatment=record["treatment"],
        muted=record["muted"],
        changed=record["changed"],
        failing=record["failing"],
        quiet=record["quiet"],
        last_item_at=record["last_at"],
    )


def _link(record: RowMapping) -> PaperSource:
    return PaperSource(
        source_id=record["source_id"],
        paper_id=record["paper_id"],
        alias=record["alias"],
        desk=record["desk"],
        treatment=record["treatment"],
        muted=record["muted"],
    )


__all__ = [
    "QUIET_DAYS",
    "TREATMENTS",
    "UNSET",
    "Count",
    "LibraryFilters",
    "LibraryPage",
    "LibraryRepository",
    "LibrarySource",
    "LibrarySummary",
    "PaperSource",
]
