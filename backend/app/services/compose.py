"""Edition composition (docs/composition.md §2, §6, §7; TASK-DK0003).

`ComposeService` is the I/O wrapper around the pure pipeline
(`app.composition.pipeline.select`). One `compose()` call is ONE transaction:

- `SELECT ... FOR UPDATE` on the profile row serialises composes of one paper
  (rule E: edition numbers are sequential and never reused),
- every section runs in layout order: feed match, claim pre-filter, `select()`
  (window, seen, duplicate, cap), rank, claim,
- the edition, its items, its cuts and the new seen rows are written
  together; a failure rolls back everything (no half-written editions).

Compose does not move `next_compose_at`: the scheduler owns it
(`app.services.scheduler`), so a manual edition leaves the schedule alone.

Persistence lives in `app.repositories.editions` (`EditionReadRepo` /
`EditionWriteRepo`); this module owns the domain decisions and the row
values. The service never commits: the caller (worker, tests) owns the
transaction. Determinism: `now` is injected once per compose and used
everywhere.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.layout import (
    Block,
    BlockItem,
    Placement,
    blocks_of,
    geometry_from_layout,
    item_blocks,
    item_text,
    pages_of,
    solve,
    type_spec_from_layout,
)
from app.composition.layout import (
    Section as LayoutSection,
)
from app.composition.pipeline import (
    CutReason,
    ItemRef,
    SectionSpec,
    select,
)
from app.core.papers import DEFAULT_WINDOW
from app.rankers import RankContext, get_ranker
from app.repositories.editions import (
    EditionReadRepo,
    EditionWriteRepo,
    PoolCandidate,
    Profile,
    Source,
)

logger = logging.getLogger("app.services.compose")

COMPOSER_VERSION = "7"

# Global per-edition ceiling (docs/composition.md §2 step 7): editions stay
# finite. Sections without a cap show everything eligible, up to this.
MAX_ITEMS_PER_EDITION = 200

# "Fresh" for the source snapshot: the source produced something within a day.
_FRESH_WINDOW = timedelta(hours=24)


def _reason(code: str, **params: object) -> dict[str, object]:
    return {"kind": "rule", "code": code, "params": params}


def _text_or_none(value: object) -> str | None:
    """A stored text field, or None when it is absent or blank."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _image_url(value: object) -> str | None:
    """The item's own picture, when the extractor stored one."""
    if not isinstance(value, Mapping):
        return None
    return _text_or_none(value.get("url"))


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
        self._reads = EditionReadRepo(session)
        self._writes = EditionWriteRepo(session)

    async def compose(self, profile_id: uuid.UUID, *, now: datetime, trigger: str) -> uuid.UUID:
        profile = await self._reads.lock_profile(profile_id)
        user_id = profile.user_id
        layout = profile.layout

        sources = await self._reads.load_sources(profile_id=profile_id, user_id=user_id)
        pool = await self._reads.load_pool(
            profile_id=profile_id,
            user_id=user_id,
            source_ids=[s.source_id for s in sources],
        )
        seen_ids, seen_urls = await self._reads.load_seen(profile_id=profile_id, user_id=user_id)
        source_priorities = {s.alias: s.priority for s in sources}
        # O(1) candidate lookup: a cut row references the candidate by its
        # version id. A miss is a data invariant violation, not a skip.
        cand_by_version = {cand.ref.item_version_id: cand for cand in pool}

        edition_id = await self._insert_edition(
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
        # Cut counts describe the edition, so two sections over the same pool
        # count each item once.
        window_cut_items: set[uuid.UUID] = set()
        seen_cut_items: set[uuid.UUID] = set()
        included_total = 0
        # INSERTs are collected and flushed with executemany: one round-trip
        # per table, not one per row.
        item_rows: list[dict[str, object]] = []
        cut_rows: list[dict[str, object]] = []

        # Layout sections are heterogeneous JSON; `dict` (not `dict[str,
        # object]`) keeps the per-key values untyped, as the pipeline expects.
        sections = cast("Sequence[dict]", layout.get("sections") or [])
        schema = layout.get("schema", 1)
        schema = schema if isinstance(schema, int) else 1
        type_spec = type_spec_from_layout(layout)
        geometry = geometry_from_layout(layout)
        # An item's row cannot be written until the layout solve knows the
        # page and the cell. Items wait here, keyed by version.
        pending: dict[
            tuple[uuid.UUID, str],
            tuple[ItemRef, str, tuple[dict[str, object], ...]],
        ] = {}
        layout_sections: list[LayoutSection] = []
        for section in sections:
            key = section["key"]
            spec = SectionSpec(
                key=key,
                window=section.get("window", DEFAULT_WINDOW),
                repeat=bool(section.get("repeat", False)),
                cap=section.get("cap"),
            )
            # Claim pre-filter: included in an earlier section, cut here.
            # Items cut earlier (e.g. by a cap) are not claimed and stay
            # eligible (docs/composition.md §2 step 5).
            matched = self._feed_match(pool, section, sources)
            for cand in matched:
                if cand.ref.item_id in claimed:
                    cut_rows.append(
                        self._cut_row(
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

            window_cut_items |= selection.counters.window_items
            seen_cut_items |= selection.counters.seen_items
            included_total += len(selection.included)

            for cut in selection.cuts:
                # `cut.item_id` is the *item* (not version) id: find the
                # candidate whose ref matches, then its version id. Look up in
                # the full pool, not `matched`: a duplicate's twin may come
                # from a source this section does not feed on.
                matched_ref = next((r for r in ordered if r.item_id == cut.item_id), None)
                if matched_ref is None:
                    raise ValueError(
                        f"section {key!r}: cut item {cut.item_id} missing from ranked candidates"
                    )
                cand = cand_by_version[matched_ref.item_version_id]
                cut_rows.append(
                    self._cut_row(
                        edition_id=edition_id,
                        user_id=user_id,
                        section_key=key,
                        cand=cand,
                        reasons=(_reason(cut.code, **cut.params),),
                    )
                )

            final_included: list[ItemRef] = []
            for ref in selection.included:
                if ref.canonical_url is not None and ref.canonical_url in included_urls:
                    cand = cand_by_version[ref.item_version_id]
                    cut_rows.append(
                        self._cut_row(
                            edition_id=edition_id,
                            user_id=user_id,
                            section_key=key,
                            cand=cand,
                            reasons=(
                                _reason(CutReason.DUPLICATE_OF, canonical_url=ref.canonical_url),
                            ),
                        )
                    )
                    continue
                final_included.append(ref)

            blocks = self._blocks_for_section(
                section=section,
                schema=schema,
                items=final_included,
                cand_by_version=cand_by_version,
                sources=sources,
            )
            # A brief or rail entry is a teaser, not the story: it keeps the
            # item eligible for the section that prints it in full
            # (docs/page-contract.md §3). Every other block claims its item.
            teaser_ids: set[uuid.UUID] = set()
            for block in blocks:
                teaser = block.style in ("brief", "rail")
                for block_item in block.items:
                    ref = cand_by_version[block_item.item_version_id].ref
                    # The placement carries which part it is and which blocks it
                    # prints, so nothing here duplicates the solver's split.
                    pending[(block_item.item_version_id, block.key)] = (
                        ref,
                        key,
                        (
                            _reason("matched_feed", alias=ref.source_alias),
                            _reason("within_window", window=spec.window),
                            _reason("unseen"),
                            *reasons_by_version[ref.item_version_id],
                        ),
                    )
                    if teaser:
                        teaser_ids.add(ref.item_id)
                        continue
                    claimed[ref.item_id] = key
                    if ref.canonical_url is not None:
                        included_urls.add(ref.canonical_url)

            # The section selected these, but no block accepted them: a block
            # declares what it holds, so an item nobody claims cannot print.
            # `cut_cap` is the capacity code that already exists; it shows on
            # the Left out page with the block named.
            assigned = {i.item_version_id for b in blocks for i in b.items}
            for ref in final_included:
                if ref.item_version_id in assigned:
                    continue
                cut_rows.append(
                    self._cut_row(
                        edition_id=edition_id,
                        user_id=user_id,
                        section_key=key,
                        cand=cand_by_version[ref.item_version_id],
                        reasons=(_reason(CutReason.CAP, section=key, block=None),),
                    )
                )

            layout_sections.append(
                LayoutSection(key=key, blocks=tuple(blocks), pages=pages_of(section, schema))
            )

            # `seen` stays the *historical* set: canonical dedup across sections
            # of this edition is the duplicate check's job (cut `duplicate_of`),
            # not the seen check's. Item identity is added so later sections
            # cannot re-include the same item by id.
            # A teaser is not "seen": the full story still has to print, in this
            # edition or a later one.
            seen_ids = frozenset(seen_ids | {ref.item_id for ref in final_included} - teaser_ids)

        # The page is solved last: only the paper as a whole knows where a
        # band ends and which page comes next.
        plan = solve(sections=layout_sections, geometry=geometry, type_spec=type_spec)
        positions: dict[str, int] = {}
        for placement in plan.placements:
            ref, section_key, reasons = pending[(placement.item_version_id, placement.block_key)]
            position = positions.get(section_key, 0)
            positions[section_key] = position + 1
            item_rows.append(
                self._item_row(
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=section_key,
                    position=position,
                    ref=ref,
                    reasons=(*reasons, _reason("placed_by_block", block=placement.block_key)),
                    placement=placement,
                )
            )

        # A dropped story was never printed. Do not claim it in another section
        # or say it was already printed there: that decision predates the solve.
        dropped_ids = {cand_by_version[v].ref.item_id for v in plan.dropped}

        # An item can carry two rows now (a teaser and its full story): any
        # pending entry of a dropped version is enough to name its section.
        pending_by_version = {version: entry for (version, _block), entry in pending.items()}

        def spurious_claim(row: dict[str, object]) -> bool:
            version_id = row.get("item_version_id")
            reasons = row.get("reasons")
            return (
                isinstance(version_id, uuid.UUID)
                and cand_by_version[version_id].ref.item_id in dropped_ids
                and isinstance(reasons, list)
                and any(
                    isinstance(r, dict) and r.get("code") == CutReason.CLAIMED_BY_SECTION
                    for r in reasons
                )
            )

        cut_rows = [row for row in cut_rows if not spurious_claim(row)]
        # A geometry failure is not a section cap. The item stays unseen so a
        # later edition can try again with a different page plan. The plan says
        # *why* it did not print: `cut_moved_for_space` when the paper had no
        # room for it, `cut_unplaceable` when no page could hold its block
        # (ADR-0016). A partial cut means the item printed and its tail did not;
        # the page carries the foot line, so it is not on the Left out page.
        for cut in plan.cuts:
            if cut.params.get("partial"):
                continue
            ref, section_key, _ = pending_by_version[cut.item_version_id]
            claimed.pop(ref.item_id, None)
            cut_rows.append(
                self._cut_row(
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=section_key,
                    cand=cand_by_version[cut.item_version_id],
                    reasons=(_reason(CutReason(cut.code), **cut.params),),
                )
            )

        await self._writes.add_items(item_rows)
        await self._writes.add_cuts(cut_rows)
        by_item = {cand.ref.item_id: cand for cand in pool}
        seen_rows = [
            {
                "profile_id": profile_id,
                "item_id": item_id,
                "first_edition_id": edition_id,
                "canonical_url": by_item[item_id].ref.canonical_url,
                "canonical_url_version": 1,
                "user_id": user_id,
            }
            for item_id in claimed
        ]
        await self._writes.mark_seen(seen_rows)
        await self._writes.set_cut_counts(
            edition_id=edition_id,
            window_cuts=len(window_cut_items),
            seen_cuts=len(seen_cut_items),
        )
        await self._writes.set_layout(
            edition_id=edition_id,
            # A paper prints at least one page even when nothing arrived: the
            # masthead and the honest empty line are still an edition. The
            # `editions_page_count_positive` CHECK says the same thing.
            page_count=max(1, plan.page_count),
            geometry=geometry.to_json(),
            type_spec=type_spec.to_json(),
        )
        return edition_id

    # --- Row values (column names; the repos own the statements) --------------

    @staticmethod
    def _item_row(
        *,
        edition_id: uuid.UUID,
        user_id: uuid.UUID,
        section_key: str,
        position: int,
        ref: ItemRef,
        reasons: tuple[dict[str, object], ...],
        placement: Placement | None = None,
    ) -> dict[str, object]:
        row: dict[str, object] = {
            "edition_id": edition_id,
            "section_key": section_key,
            "position": position,
            "item_version_id": ref.item_version_id,
            # What a bounded reading unit prints (a brief's clipped headline
            # and text, a cut story's foot). The renderer draws this value; it
            # does not re-truncate (docs/page-contract.md).
            "display": dict(placement.display) if placement is not None else {},
            "reasons": list(reasons),
            "user_id": user_id,
        }
        if placement is not None:
            # The row is the page (docs/composer-design.md §14). A story longer
            # than a place prints as parts, each naming its own block range.
            row.update(
                {
                    "page": placement.page,
                    "row": placement.row,
                    "col": placement.col,
                    "col_span": placement.col_span,
                    "row_span": placement.row_span,
                    "block_key": placement.block_key,
                    "role": placement.role,
                    "part": placement.part,
                    "parts": placement.parts,
                    "block_start": placement.block_start,
                    "block_end": placement.block_end,
                    "continues_on_page": placement.continues_on_page,
                    "continued_from_page": placement.continued_from_page,
                    "lines": placement.lines,
                }
            )
        return row

    @staticmethod
    def _cut_row(
        *,
        edition_id: uuid.UUID,
        user_id: uuid.UUID,
        section_key: str,
        cand: PoolCandidate,
        reasons: tuple[dict[str, object], ...],
    ) -> dict[str, object]:
        return {
            "edition_id": edition_id,
            "section_key": section_key,
            "item_version_id": cand.ref.item_version_id,
            "source_id": cand.source_id,
            "title_snapshot": cand.title,
            "url_snapshot": cand.url,
            "reasons": list(reasons),
            "user_id": user_id,
        }

    # --- Per-section helpers --------------------------------------------------

    @classmethod
    def _blocks_for_section(
        cls,
        *,
        section: dict,
        schema: int,
        items: Sequence[ItemRef],
        cand_by_version: Mapping[uuid.UUID, PoolCandidate],
        sources: list[Source],
    ) -> list[Block]:
        """Assign the section's items to its blocks, in block order.

        Order is the only priority lever (docs/composer-design.md §3.3), so the
        first block takes the first items its selection accepts, up to `max`,
        and a later block only sees what is left.
        """
        assigned: set[uuid.UUID] = set()
        blocks: list[Block] = []
        source_name = {s.source_id: s.name for s in sources}
        for spec in blocks_of(section, schema):
            taken: list[BlockItem] = []
            for ref in items:
                if ref.item_version_id in assigned:
                    continue
                if spec.max_items is not None and len(taken) >= spec.max_items:
                    break
                cand = cand_by_version[ref.item_version_id]
                if spec.selection and not cls._selection_accepts(spec.selection, cand, sources):
                    continue
                taken.append(
                    BlockItem(
                        item_version_id=ref.item_version_id,
                        text=item_text(cand.title, cand.payload),
                        blocks=item_blocks(cand.payload),
                        title=cand.title,
                        summary=_text_or_none(cand.payload.get("summary")),
                        byline=_text_or_none(cand.payload.get("author")),
                        image_url=_image_url(cand.payload.get("image")),
                        # The brief's source line prints this name, on the row
                        # the composer charges for it (docs/page-contract.md §4).
                        source=source_name.get(cand.source_id) or None,
                    )
                )
                assigned.add(ref.item_version_id)
            blocks.append(
                Block(key=spec.key, items=tuple(taken), media=spec.media, style=spec.style)
            )
        return blocks

    @classmethod
    def _selection_accepts(
        cls, selection: Mapping[str, object], cand: PoolCandidate, sources: list[Source]
    ) -> bool:
        return bool(cls._feed_match([cand], cls._selection_as_section(selection), sources))

    @staticmethod
    def _selection_as_section(selection: Mapping[str, object]) -> dict:
        """A block's selection uses the same vocabulary as a section's.

        Schema 3 writes `tags` and `types` at the top level; the matcher reads
        them under `feed`. Normalising here keeps one matcher, not two.
        """
        feed = selection.get("feed")
        if isinstance(feed, Mapping):
            return {"feed": dict(feed), "types": selection.get("types")}
        if "aliases" in selection or "tags" in selection:
            return {
                "feed": {"aliases": selection.get("aliases"), "tags": selection.get("tags")},
                "types": selection.get("types"),
            }
        return dict(selection)

    @staticmethod
    def _feed_match(
        pool: list[PoolCandidate], section: dict, sources: list[Source]
    ) -> list[PoolCandidate]:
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

    async def _insert_edition(
        self,
        *,
        profile: Profile,
        sources: list[Source],
        pool: list[PoolCandidate],
        now: datetime,
        trigger: str,
    ) -> uuid.UUID:
        profile_id = profile.id
        user_id = profile.user_id
        number = await self._reads.next_edition_number(profile_id)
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
        return await self._writes.insert_edition(
            profile_id=profile_id,
            number=number,
            local_date=_local_date(now, profile.schedule),
            composed_at=now,
            trigger=trigger,
            frozen_layout=profile.layout,
            frozen_sources=frozen_sources,
            composer_version=COMPOSER_VERSION,
            user_id=user_id,
        )
