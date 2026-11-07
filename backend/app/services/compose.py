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
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.arrange import CUT_MOVED_FOR_SPACE
from app.composition.errors import EditionPageLimitError
from app.composition.facets import facets_of
from app.composition.layout import (
    Block,
    BlockItem,
    BlockSpec,
    LayoutPlan,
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
    CutRecord,
    ItemRef,
    SectionSpec,
    select,
)
from app.composition.sheet import PageGeometry
from app.composition.sketch import sketch_pool
from app.composition.typography import TypeSpec
from app.core.papers import DEFAULT_WINDOW
from app.core.schedule import parse_timezone
from app.rankers import RankContext, get_ranker
from app.repositories.editions import (
    EditionReadRepo,
    EditionWriteRepo,
    PoolCandidate,
    Profile,
    Source,
)
from app.services.editions import DEFAULT_QUIET

logger = logging.getLogger("app.services.compose")

COMPOSER_VERSION = "8"

# Global per-edition ceiling (docs/composition.md §2 step 7): editions stay
# finite. Sections without a cap show everything eligible, up to this.
MAX_ITEMS_PER_EDITION = 200

# "Fresh" for the source snapshot: the source produced something within a day.
_FRESH_WINDOW = timedelta(hours=24)

# How many pointers a contents block takes when it names no `max` (ADR-0045).
# A front-page contents line is a handful of names, not a second index.
DEFAULT_POINTERS = 5


@dataclass(frozen=True)
class Composed:
    """Everything one compose decided, before a single row is written.

    `compose()` is `persist(plan())`. A preview stops after `plan()`, so the
    page it draws is the page the scheduler would make, from the same reads and
    the same solver, with no edition, no cut and no seen row written.
    """

    edition_id: uuid.UUID
    profile_id: uuid.UUID
    user_id: uuid.UUID
    number: int
    local_date: date
    composed_at: datetime
    trigger: str
    frozen_layout: Mapping[str, object]
    frozen_sources: Mapping[str, object]
    composer_version: str
    item_rows: list[dict[str, object]]
    cut_rows: list[dict[str, object]]
    seen_rows: list[dict[str, object]]
    window_cuts: int
    seen_cuts: int
    page_count: int
    geometry: Mapping[str, object]
    type_spec: Mapping[str, object]
    # Per section: the pages it may spend, the pages it spent, what it placed and
    # what its sources held (docs/paper-flow-design.md §5). The preview reads it
    # to tell a quiet section from a broken source; a stored edition ignores it.
    fill: tuple[Mapping[str, object], ...] = ()
    # One line per quiet section, where the composer charged it (ADR-0047). The
    # stored edition prints them, so a reader of a past paper also learns that
    # Books had nothing, instead of wondering where it went.
    notes: tuple[Mapping[str, object], ...] = ()

    @property
    def item_version_ids(self) -> tuple[uuid.UUID, ...]:
        """The versions the page prints, in no particular order."""
        return tuple(
            version
            for version in (row.get("item_version_id") for row in self.item_rows)
            if isinstance(version, uuid.UUID)
        )


def _fill(
    layout: Mapping[str, object],
    plan: LayoutPlan,
    available: Mapping[str, int],
    *,
    schema: int,
) -> tuple[Mapping[str, object], ...]:
    """What each section may spend, spent and had to choose from.

    The preview turns this into the sentence under the sheet ("2 of 4 pages —
    your sources hold 9 items since 12 October"), which is what separates a quiet
    section from a broken source (TASK-DK0123). `pages_used` counts the pages a
    section *starts* a unit on, the same rule its allowance is measured by
    (`_over_budget`), so the two numbers are comparable: a page it merely shares
    with the section above, or a page a story continues onto, is not its spend.

    `starts_on` is the letter the section begins at, which is the only thing a
    reader can navigate by. It is derived after the page is solved, never
    authored, and it is `None` for a quiet section: the paper charges it no page
    (ADR-0047), so claiming one would be a map to nowhere.
    """
    started: dict[str, set[str]] = {}
    placed: dict[str, set[uuid.UUID]] = {}
    first_page: dict[str, str] = {}
    for placement in plan.placements:
        if placement.block_start in (0, None):
            started.setdefault(placement.section_key, set()).add(placement.page)
        placed.setdefault(placement.section_key, set()).add(placement.item_version_id)
        # The solve emits placements in reading order, so a section's first
        # placement names the page it starts on.
        first_page.setdefault(placement.section_key, placement.page)

    sections = layout.get("sections")
    out: list[Mapping[str, object]] = []
    for section in sections if isinstance(sections, list) else []:
        if not isinstance(section, Mapping):
            continue
        key = section.get("key")
        if not isinstance(key, str):
            continue
        title = section.get("title")
        used = started.get(key, set())
        out.append(
            {
                "section_key": key,
                "title": title if isinstance(title, str) else key,
                "pages_allowance": pages_of(section, schema),
                "pages_used": len(used),
                "starts_on": first_page.get(key),
                "items_placed": len(placed.get(key, set())),
                "items_available": available.get(key, 0),
                "quiet": not placed.get(key),
            }
        )
    return tuple(out)


def _notes(layout: Mapping[str, object], plan: LayoutPlan) -> tuple[Mapping[str, object], ...]:
    """The quiet sections' lines, with the copy the layout already owns.

    The composer knows *where* a note goes; the layout knows *what it says*. A
    note repeats neither: its title and its sentence are read from the section,
    so the paper and the settings surface never disagree.
    """
    by_key: dict[str, Mapping[str, object]] = {}
    sections = layout.get("sections")
    for section in sections if isinstance(sections, list) else []:
        if isinstance(section, Mapping) and isinstance(section.get("key"), str):
            by_key[section["key"]] = section
    out: list[Mapping[str, object]] = []
    for note in plan.notes:
        section = by_key.get(note.section_key, {})
        title = section.get("title")
        empty = section.get("empty")
        out.append(
            {
                "section_key": note.section_key,
                "title": title if isinstance(title, str) else note.section_key,
                "text": empty if isinstance(empty, str) else DEFAULT_QUIET,
                "page": note.page,
                "row": note.row,
            }
        )
    return tuple(out)


def _reason(code: str, **params: object) -> dict[str, object]:
    return {"kind": "rule", "code": code, "params": params}


def _hand_back_target(
    *,
    cand: PoolCandidate,
    after: int,
    sections: Sequence[LayoutSection],
    matched: Mapping[str, set[uuid.UUID]],
) -> tuple[str, str] | None:
    """The first later section, and its first block, that would take the item.

    A section must already have matched the item's version, so the window and
    the feed are the section's own; a contents block never takes an item from
    its own section (ADR-0045), and a typed block takes only its type.
    """
    for section in list(sections)[after + 1 :]:
        if cand.ref.item_version_id not in matched.get(section.key, set()):
            continue
        for block in section.blocks:
            if block.look == "contents":
                continue
            if block.media is not None and block.media != cand.item_type:
                continue
            return section.key, block.key
    return None


def _drop_claim_rows(
    rows: list[dict[str, object]], recovered: set[uuid.UUID]
) -> list[dict[str, object]]:
    """Drop a "claimed by section" row for a story that printed here instead."""

    def claimed_elsewhere(row: dict[str, object]) -> bool:
        if row.get("item_version_id") not in recovered:
            return False
        reasons = row.get("reasons")
        return isinstance(reasons, list) and any(
            isinstance(reason, dict) and reason.get("code") == CutReason.CLAIMED_BY_SECTION
            for reason in reasons
        )

    return [row for row in rows if not claimed_elsewhere(row)]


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


@dataclass(frozen=True, slots=True)
class Feed:
    """What a section or block takes: source aliases and source tags.

    Kinds (`feed.types`: article, video, audio) are no longer a facet: a source
    carries tags, and a tag routes an item, so a video reaches a section only
    if its source is chosen. (A stored `types` key is ignored.)
    """

    aliases: frozenset[str]
    tags: frozenset[str]

    @property
    def all_sources(self) -> bool:
        """No source is named, so every linked source is in."""
        return not self.aliases and not self.tags


def _names(*values: object) -> frozenset[str]:
    """The strings in the given values. A bare string counts as one."""
    names: set[str] = set()
    for value in values:
        if isinstance(value, str):
            names.add(value)
        elif isinstance(value, Sequence):
            names.update(v for v in value if isinstance(v, str))
    return frozenset(names)


def _feed_of(section: Mapping[str, object]) -> Feed:
    """Read one selection rule from either stored shape (design §3.2).

    Writers emit `feed: {aliases, tags}`; older layouts and block
    `selection` maps carry the same keys at the top level. Both shapes are
    read here, so one matcher serves a section and a block.
    """
    feed = section.get("feed")
    nested = feed if isinstance(feed, Mapping) else {}
    return Feed(
        aliases=_names(nested.get("aliases"), section.get("aliases")),
        # A channel is a reader-named word, so case is spelling, not identity:
        # `Tech` on a source routes a section written `tech` (TASK-DK0102).
        tags=frozenset(name.casefold() for name in _names(nested.get("tags"), section.get("tags"))),
    )


def _owner_timezone(profile: object) -> tzinfo | None:
    """The owner's timezone, so the agenda groups by their day (design §5.6).

    It is frozen with the edition: a past edition never re-groups.
    """
    schedule = getattr(profile, "schedule", None)
    if not isinstance(schedule, dict):
        return None
    try:
        return parse_timezone(schedule["timezone"])
    except (KeyError, ValueError):
        return None


def _local_date(now: datetime, schedule: dict) -> date:
    """The edition's `local_date`: the owner's calendar day, UTC on failure.

    The schedule contract (parsing, DST rules, slot math) is
    `app.core.schedule` (rule L); here only the calendar day is needed.
    """
    try:
        tz = parse_timezone(schedule["timezone"])
    except (KeyError, ValueError):
        return now.astimezone(UTC).date()
    return now.astimezone(tz).date()


class ComposeService:
    """Composes one edition for one paper. The session's transaction is the
    caller's; `compose()` writes everything and returns the edition id."""

    def __init__(self, session: AsyncSession) -> None:
        self._reads = EditionReadRepo(session)
        self._writes = EditionWriteRepo(session)

    async def compose(self, profile_id: uuid.UUID, *, now: datetime, trigger: str) -> uuid.UUID:
        """Compose one edition and write it."""
        return await self.persist(await self.plan(profile_id, now=now, trigger=trigger))

    async def plan(
        self,
        profile_id: uuid.UUID,
        *,
        now: datetime,
        trigger: str,
        layout: Mapping[str, object] | None = None,
        fullest: bool = False,
        sketch: bool = False,
    ) -> Composed:
        """Decide the edition. Reads only: no row is written.

        The preview endpoint stops here, so a change to the composer reaches the
        reader's preview and the printed paper at the same moment. A caller that
        passes `layout` drafts a version the paper has not saved, and then the
        profile is read without a lock: a draft must not queue behind a compose.

        `fullest` is the preview's second question: what does each section look
        like when it is full (TASK-DK0123). It turns the window and the seen set
        off, keeps every cap and the page budget, and uses only real items, so
        the answer is the reader's own paper at its fullest rather than a shape
        invented for the occasion. A compose never passes it.

        `sketch` is the third question (ADR-0047 §3): *what does this shape look
        like with type in it?* It copies the reader's own items until every
        allowance can be met (`app.composition.sketch`), then composes for real —
        same caps, same page budget, same looks, same measures. Only the supply
        is pretend, nothing is written, and every sheet it draws says so. A
        compose never passes it.
        """
        profile = (
            await self._reads.lock_profile(profile_id)
            if layout is None
            else await self._reads.read_profile(profile_id)
        )
        user_id = profile.user_id
        layout = profile.layout if layout is None else layout

        sources = await self._reads.load_sources(profile_id=profile_id, user_id=user_id)
        pool = await self._reads.load_pool(
            profile_id=profile_id,
            user_id=user_id,
            source_ids=[s.source_id for s in sources],
            now=now,
        )
        seen_ids, seen_urls = await self._reads.load_seen(profile_id=profile_id, user_id=user_id)
        if fullest or sketch:
            # Nothing is "already seen" in a question about what the section
            # could hold; the caps still decide what actually prints.
            seen_ids, seen_urls = frozenset(), frozenset()
        # The copies a sketch invented. A preview cannot read their content back
        # from the database — they are not rows — so the plan carries their
        # headline and the reader draws placeholder type in their measured space.
        sketch_versions: frozenset[uuid.UUID] = frozenset()
        if sketch:
            real_versions = {cand.ref.item_version_id for cand in pool}
            pool = sketch_pool(pool)
            sketch_versions = frozenset(cand.ref.item_version_id for cand in pool) - real_versions
        source_priorities = {s.alias: s.priority for s in sources}
        # O(1) candidate lookup: a cut row references the candidate by its
        # version id. A miss is a data invariant violation, not a skip.
        cand_by_version = {cand.ref.item_version_id: cand for cand in pool}

        edition_id = uuid.uuid4()
        number, local_date, frozen_sources = await self._header(
            profile=profile, sources=sources, pool=pool, now=now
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
        # What each section could print that day, before its cap and its pages
        # (TASK-DK0123: the preview's fill reading).
        available: dict[str, int] = {}
        # What each section's feed could reach, per version, and the window it
        # asked for. The hand-back pass reads both without re-matching.
        matched_by_section: dict[str, set[uuid.UUID]] = {}
        windows_by_section: dict[str, str] = {}
        # What each section selected, for the contents pass after the loop: a
        # pointer names an item that section already decided to print in full
        # (ADR-0045 §3).
        selected_by_section: dict[str, list[ItemRef]] = {}
        # The authored spec of each block, so the contents pass knows what a
        # block asked for without re-reading the layout (ADR-0045 §2).
        specs_by_section: dict[str, tuple[BlockSpec, ...]] = {}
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
            block_specs = blocks_of(section, schema)
            # A block can choose sources outside the section defaults. Only
            # linked sources are in pool; each block is filtered again when
            # assigned so those extra candidates cannot leak into other blocks.
            section_matched_ids = {
                cand.ref.item_version_id for cand in self._feed_match(pool, section, sources)
            }
            matched_ids = set(section_matched_ids)
            for block_spec in block_specs:
                if block_spec.look == "contents":
                    continue
                feed = _feed_of(block_spec.selection)
                if not feed.all_sources:
                    matched_ids.update(
                        cand.ref.item_version_id
                        for cand in self._feed_match(pool, block_spec.selection, sources)
                    )
            matched = [cand for cand in pool if cand.ref.item_version_id in matched_ids]
            matched_by_section[key] = set(matched_ids)
            windows_by_section[key] = spec.window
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
            # A cut names the *item*, not the version, and a cut can outnumber
            # the pool: index the ranked list once instead of scanning it per
            # cut. First-wins keeps the old scan's first-match semantics.
            first_by_item: dict[uuid.UUID, ItemRef] = {}
            for ref in ordered:
                first_by_item.setdefault(ref.item_id, ref)

            if included_total >= MAX_ITEMS_PER_EDITION:
                selection = select(
                    section=spec,
                    pool=[],
                    seen=frozenset(),
                    seen_canonical_urls=frozenset(),
                    now=now,
                    ignore_window=fullest or sketch,
                )
            else:
                selection = select(
                    section=replace(spec, cap=None),
                    pool=ordered,
                    seen=seen_ids,
                    seen_canonical_urls=seen_urls,
                    now=now,
                    ignore_window=fullest or sketch,
                )
            reservations: dict[str, uuid.UUID] = {}
            if spec.cap is not None:
                ordered_items, reservations = self._block_priority(
                    section, schema, selection.included, cand_by_version, sources
                )
                selection = replace(
                    selection,
                    included=tuple(ordered_items[: spec.cap]),
                    cuts=selection.cuts
                    + tuple(
                        CutRecord(item_id=ref.item_id, code=CutReason.CAP)
                        for ref in ordered_items[spec.cap :]
                    ),
                )
                selected_ids = {ref.item_version_id for ref in selection.included}
                reservations = {
                    key: version for key, version in reservations.items() if version in selected_ids
                }
            # What the section had to choose from: the window and the seen set
            # said yes, the cap has not spoken yet. This is the number behind
            # "your sources hold 9 items since 12 October".
            available[key] = len(selection.included) + sum(
                1 for cut in selection.cuts if cut.code == CutReason.CAP
            )

            window_cut_items |= selection.counters.window_items
            seen_cut_items |= selection.counters.seen_items
            included_total += len(selection.included)

            for cut in selection.cuts:
                # `cut.item_id` is the *item* (not version) id: find the
                # candidate whose ref matches, then its version id.
                matched_ref = first_by_item.get(cut.item_id)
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

            specs_by_section[key] = blocks_of(section, schema)
            blocks = self._blocks_for_section(
                section=section,
                schema=schema,
                items=final_included,
                cand_by_version=cand_by_version,
                sources=sources,
                reservations=reservations,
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
                            (
                                _reason("matched_feed", alias=ref.source_alias)
                                if ref.item_version_id in section_matched_ids
                                else _reason(
                                    "matched_feed", alias=ref.source_alias, block=block.key
                                )
                            ),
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

            selected_by_section[key] = list(final_included)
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

        # A contents block takes nothing from its own section, so it is filled
        # after every section has selected (ADR-0045 §3): one loop decides what
        # the paper prints, and one pass reads that answer.
        layout_sections = self._fill_contents(
            layout_sections,
            specs_by_section=specs_by_section,
            selected_by_section=selected_by_section,
            cand_by_version=cand_by_version,
            pending=pending,
            sources=sources,
        )

        # The page is solved last: only the paper as a whole knows where a
        # band ends and which page comes next.
        plan = solve(
            sections=layout_sections,
            geometry=geometry,
            type_spec=type_spec,
            timezone=_owner_timezone(profile),
            # The reader's choice: a section past its allowance either cuts the
            # extra stories or prints them at the back (ADR-0047).
            overflow=layout.get("overflow") == "continue",
        )
        # A claim comes from selection, but only a placement may keep it
        # (ADR-0052). One extra solve offers each story a section shed for space
        # to the first later section that can print it.
        plan, cut_rows = self._hand_back(
            plan=plan,
            sections=layout_sections,
            matched_versions=matched_by_section,
            windows=windows_by_section,
            pending=pending,
            cut_rows=cut_rows,
            cand_by_version=cand_by_version,
            geometry=geometry,
            type_spec=type_spec,
            profile=profile,
            layout=layout,
            sources=sources,
        )
        printed_versions = {placement.item_version_id for placement in plan.placements}
        positions: dict[str, int] = {}
        for placement in plan.placements:
            ref, section_key, reasons = pending[(placement.item_version_id, placement.block_key)]
            position = positions.get(section_key, 0)
            positions[section_key] = position + 1
            row = self._item_row(
                edition_id=edition_id,
                user_id=user_id,
                section_key=section_key,
                position=position,
                ref=ref,
                reasons=(*reasons, _reason("placed_by_block", block=placement.block_key)),
                placement=placement,
            )
            if placement.item_version_id in sketch_versions:
                # A sample has no row to join to, so the plan names it here. The
                # pane draws placeholder type at the measured rows; the words it
                # borrowed to measure are not sent (ADR-0047 §4).
                cand = cand_by_version[placement.item_version_id]
                row.update(
                    {
                        "sketch": True,
                        "title": cand.title,
                        "url": cand.url,
                        "type": cand.item_type,
                        "published_at": ref.published_at,
                    }
                )
            item_rows.append(row)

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
        contents_blocks = {
            (section.key, block.key)
            for section in layout_sections
            for block in section.blocks
            if block.look == "contents"
        }
        # A geometry failure is not a section cap. The item stays unseen so a
        # later edition can try again with a different page plan. The plan says
        # *why* it did not print: `cut_moved_for_space` when the paper had no
        # room for it, `cut_unplaceable` when no page could hold its block
        # (ADR-0016). A partial cut means the item printed and its tail did not;
        # the page carries the foot line, so it is not on the Left out page.
        for cut in plan.cuts:
            if cut.params.get("partial"):
                continue
            if cut.item_version_id in printed_versions:
                # The story printed in a later section that had room (ADR-0052).
                # "Left out" would be false, and the claim must stand so the
                # item becomes seen.
                continue
            if (cut.params.get("section"), cut.params.get("block")) in contents_blocks:
                # A pointer is not the item: the story still printed, so a
                # "left out" row would be false (ADR-0045 §3).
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

        by_item = {cand.ref.item_id: cand for cand in pool}
        seen_rows: list[dict[str, object]] = [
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
        return Composed(
            fill=_fill(layout, plan, available, schema=schema),
            notes=_notes(layout, plan),
            edition_id=edition_id,
            profile_id=profile_id,
            user_id=user_id,
            number=number,
            local_date=local_date,
            composed_at=now,
            trigger=trigger,
            frozen_layout=cast("Mapping[str, object]", layout),
            frozen_sources=frozen_sources,
            composer_version=COMPOSER_VERSION,
            item_rows=item_rows,
            cut_rows=cut_rows,
            seen_rows=seen_rows,
            window_cuts=len(window_cut_items),
            seen_cuts=len(seen_cut_items),
            # A paper prints at least one page even when nothing arrived: the
            # masthead and the honest empty line are still an edition. The
            # `editions_page_count_positive` CHECK says the same thing.
            page_count=max(1, plan.page_count),
            geometry=geometry.to_json(),
            type_spec=type_spec.to_json(),
        )

    async def persist(self, composed: Composed) -> uuid.UUID:
        """Write a decided edition. One transaction, as before."""
        await self._writes.insert_edition(
            edition_id=composed.edition_id,
            profile_id=composed.profile_id,
            number=composed.number,
            local_date=composed.local_date,
            composed_at=composed.composed_at,
            trigger=composed.trigger,
            frozen_layout=composed.frozen_layout,
            frozen_sources=composed.frozen_sources,
            composer_version=composed.composer_version,
            user_id=composed.user_id,
            notes=composed.notes,
        )
        await self._writes.add_items(composed.item_rows)
        await self._writes.add_cuts(composed.cut_rows)
        await self._writes.mark_seen(composed.seen_rows)
        await self._writes.set_cut_counts(
            edition_id=composed.edition_id,
            window_cuts=composed.window_cuts,
            seen_cuts=composed.seen_cuts,
        )
        await self._writes.set_layout(
            edition_id=composed.edition_id,
            page_count=composed.page_count,
            geometry=composed.geometry,
            type_spec=composed.type_spec,
        )
        return composed.edition_id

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
                    # The column carries the drawing role the schema allows
                    # (main, filler, pull_quote), not the reading unit. A tile
                    # is a main element of its block; its unit travels in
                    # `display` (compose.walk).
                    "role": "main" if placement.role == "tile" else placement.role,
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
    def _block_priority(
        cls,
        section: Mapping[str, object],
        schema: int,
        items: Sequence[ItemRef],
        cand_by_version: Mapping[uuid.UUID, PoolCandidate],
        sources: list[Source],
    ) -> tuple[list[ItemRef], dict[str, uuid.UUID]]:
        """Reserve one item per block, then fill blocks in authored order."""
        specs = [s for s in blocks_of(section, schema) if s.look != "contents" and s.max_items != 0]
        reservations: dict[str, uuid.UUID] = {}
        used: set[uuid.UUID] = set()
        ordered: list[ItemRef] = []

        def accepts(block: BlockSpec, ref: ItemRef) -> bool:
            selection = block.selection if not _feed_of(block.selection).all_sources else section
            return cls._selection_accepts(selection, cand_by_version[ref.item_version_id], sources)

        for block in specs:
            for ref in items:
                if ref.item_version_id not in used and accepts(block, ref):
                    reservations[block.key] = ref.item_version_id
                    used.add(ref.item_version_id)
                    ordered.append(ref)
                    break
        for block in specs:
            remaining = (
                None
                if block.max_items is None
                else block.max_items - int(block.key in reservations)
            )
            for ref in items:
                if remaining == 0:
                    break
                if ref.item_version_id not in used and accepts(block, ref):
                    used.add(ref.item_version_id)
                    ordered.append(ref)
                    if remaining is not None:
                        remaining -= 1
        ordered.extend(ref for ref in items if ref.item_version_id not in used)
        return ordered, reservations

    @classmethod
    def _blocks_for_section(
        cls,
        *,
        section: dict,
        schema: int,
        items: Sequence[ItemRef],
        cand_by_version: Mapping[uuid.UUID, PoolCandidate],
        sources: list[Source],
        reservations: Mapping[str, uuid.UUID] | None = None,
    ) -> list[Block]:
        """Assign the section's items to its blocks, in block order.

        Capped sections reserve one item per block first. Otherwise the first
        block takes the first items its selection accepts, up to `max`, and a
        later block only sees what is left.
        """
        assigned: set[uuid.UUID] = set()
        reserved = reservations or {}
        reserved_ids = set(reserved.values())
        blocks: list[Block] = []
        source_name = {s.source_id: s.name for s in sources}
        for spec in blocks_of(section, schema):
            if spec.look == "contents":
                # A contents block takes no items from its own section: its
                # pointers are filled after every section has selected
                # (ADR-0045 §3), so it must not consume this section's items.
                blocks.append(
                    Block(
                        key=spec.key,
                        items=(),
                        media=spec.media,
                        style=spec.style,
                        look=spec.look,
                        width=spec.width,
                        height=spec.height,
                        from_sections=spec.from_sections,
                        tags=spec.tags,
                    )
                )
                continue
            taken: list[BlockItem] = []
            selection = spec.selection if not _feed_of(spec.selection).all_sources else section
            for ref in items:
                if ref.item_version_id in assigned:
                    continue
                if (
                    ref.item_version_id in reserved_ids
                    and reserved.get(spec.key) != ref.item_version_id
                ):
                    continue
                if spec.max_items is not None and len(taken) >= spec.max_items:
                    break
                cand = cand_by_version[ref.item_version_id]
                if not cls._selection_accepts(selection, cand, sources):
                    continue
                taken.append(cls._block_item(cand, source_name))
                assigned.add(ref.item_version_id)
            blocks.append(
                Block(
                    key=spec.key,
                    items=tuple(taken),
                    media=spec.media,
                    style=spec.style,
                    look=spec.look,
                    width=spec.width,
                )
            )
        return blocks

    @staticmethod
    def _block_item(cand: PoolCandidate, source_name: Mapping[uuid.UUID, str]) -> BlockItem:
        """One item as a block holds it, measured once for every look."""
        return BlockItem(
            item_version_id=cand.ref.item_version_id,
            text=item_text(cand.title, cand.payload),
            blocks=item_blocks(cand.payload),
            title=cand.title,
            summary=_text_or_none(cand.payload.get("summary")),
            byline=_text_or_none(cand.payload.get("author")),
            image_url=_image_url(cand.payload.get("image")),
            item_type=cand.item_type,
            # The typed view a look draws, built once here and frozen on the
            # placement by the walk.
            facets=facets_of(
                cand.item_type,
                cand.title,
                cand.payload,
                published_at=cand.ref.published_at,
            ),
            # The brief's source line prints this name, on the row the composer
            # charges for it (docs/page-contract.md §4).
            source=source_name.get(cand.source_id) or None,
        )

    # A shed story may be offered again only when a section ran out of paper.
    # A cap, a seen row, a claim or the ceiling is not recoverable (ADR-0052).
    _HAND_BACK_REASONS = frozenset({"front_page", "budget"})

    def _hand_back(
        self,
        *,
        plan: LayoutPlan,
        sections: Sequence[LayoutSection],
        matched_versions: Mapping[str, set[uuid.UUID]],
        windows: Mapping[str, str],
        pending: dict[
            tuple[uuid.UUID, str],
            tuple[ItemRef, str, tuple[dict[str, object], ...]],
        ],
        cut_rows: list[dict[str, object]],
        cand_by_version: Mapping[uuid.UUID, PoolCandidate],
        geometry: PageGeometry,
        type_spec: TypeSpec,
        profile: Profile,
        layout: Mapping[str, object],
        sources: Sequence[Source],
    ) -> tuple[LayoutPlan, list[dict[str, object]]]:
        """Offer each story a section shed for space to the first later section.

        A claim comes from selection, but only a placement may keep it. The shed
        item is appended **after** the receiving section's own stories, so that
        section never loses its coverage to a hand-back, and it prints with no
        marker in the reader's view. One extra solve, so the work is bounded and
        deterministic; recovery does not chain past that one section (ADR-0052).
        """
        order = {section.key: index for index, section in enumerate(sections)}
        printed = {placement.item_version_id for placement in plan.placements}
        source_name = {source.source_id: source.name for source in sources}
        additions: dict[tuple[str, str], list[BlockItem]] = {}
        added: dict[
            tuple[uuid.UUID, str],
            tuple[ItemRef, str, tuple[dict[str, object], ...]],
        ] = {}
        offered: set[uuid.UUID] = set()
        for cut in plan.cuts:
            if cut.code != CUT_MOVED_FOR_SPACE or cut.params.get("partial"):
                continue
            if cut.params.get("reason") not in self._HAND_BACK_REASONS:
                continue
            claimant = cut.params.get("section")
            if not isinstance(claimant, str) or claimant not in order:
                continue
            if cut.item_version_id in printed:
                continue
            cand = cand_by_version[cut.item_version_id]
            if cand.ref.item_id in offered:
                continue
            offered.add(cand.ref.item_id)
            target = _hand_back_target(
                cand=cand,
                after=order[claimant],
                sections=sections,
                matched=matched_versions,
            )
            if target is None:
                continue
            section_key, block_key = target
            additions.setdefault((section_key, block_key), []).append(
                self._block_item(cand, source_name)
            )
            added[(cut.item_version_id, block_key)] = (
                cand.ref,
                section_key,
                (
                    _reason("matched_feed", alias=cand.ref.source_alias, block=block_key),
                    _reason("within_window", window=windows.get(section_key, DEFAULT_WINDOW)),
                    _reason("unseen"),
                ),
            )
        if not additions:
            return plan, cut_rows

        def extended(section: LayoutSection) -> LayoutSection:
            blocks = tuple(
                replace(block, items=(*block.items, *additions[(section.key, block.key)]))
                if (section.key, block.key) in additions
                else block
                for block in section.blocks
            )
            return replace(section, blocks=blocks)

        try:
            second = solve(
                sections=tuple(extended(section) for section in sections),
                geometry=geometry,
                type_spec=type_spec,
                timezone=_owner_timezone(profile),
                overflow=layout.get("overflow") == "continue",
            )
        except EditionPageLimitError:
            # The hand-back would push the paper past the ceiling. The paper
            # keeps the plan it had; a growth it cannot afford is refused.
            return plan, cut_rows
        recovered = {
            version
            for version, _section in added
            if version in {placement.item_version_id for placement in second.placements}
        }
        if not recovered or len(second.placements) <= len(plan.placements):
            # Refused: the shed cuts stand and the item stays unseen, so a later
            # edition tries again (ADR-0052 rule 3).
            return plan, cut_rows
        pending.update({key: entry for key, entry in added.items() if key[0] in recovered})
        return second, _drop_claim_rows(cut_rows, recovered)

    @classmethod
    def _fill_contents(
        cls,
        sections: Sequence[LayoutSection],
        *,
        specs_by_section: Mapping[str, tuple[BlockSpec, ...]],
        selected_by_section: Mapping[str, Sequence[ItemRef]],
        cand_by_version: Mapping[uuid.UUID, PoolCandidate],
        pending: dict[tuple[uuid.UUID, str], tuple[ItemRef, str, tuple[dict[str, object], ...]]],
        sources: list[Source],
    ) -> list[LayoutSection]:
        """Point each contents block at stories the paper prints in full.

        The entries are not a second selection (ADR-0045 §3): they are the items
        the named sections already decided to print, in the order they were
        ranked, filtered by the block's tags and capped by its `max`. The page
        letter is resolved after the layout, not here.
        """
        source_name = {s.source_id: s.name for s in sources}
        # The reasons the target's own section recorded, copied onto the pointer
        # row so the edition can explain why the pointer prints at all.
        reasons_by_version = {version: entry[2] for (version, _block), entry in pending.items()}
        filled: list[LayoutSection] = []
        for section in sections:
            specs = specs_by_section.get(section.key, ())
            blocks: list[Block] = []
            for index, block in enumerate(section.blocks):
                spec = specs[index] if index < len(specs) else None
                if block.look != "contents" or spec is None:
                    blocks.append(block)
                    continue
                items: list[BlockItem] = []
                seen: set[uuid.UUID] = set()
                wanted = {tag.casefold() for tag in spec.tags}
                limit = spec.max_items if spec.max_items is not None else DEFAULT_POINTERS
                for key in spec.from_sections:
                    for ref in selected_by_section.get(key, ()):
                        if len(items) >= limit:
                            break
                        if ref.item_version_id in seen:
                            continue
                        cand = cand_by_version.get(ref.item_version_id)
                        if cand is None:
                            continue
                        tags = cand.payload.get("tags")
                        carried = (
                            {tag.casefold() for tag in tags if isinstance(tag, str)}
                            if isinstance(tags, list)
                            else set()
                        )
                        if wanted and wanted.isdisjoint(carried):
                            continue
                        items.append(cls._block_item(cand, source_name))
                        seen.add(ref.item_version_id)
                        pending[(ref.item_version_id, block.key)] = (
                            ref,
                            section.key,
                            reasons_by_version.get(ref.item_version_id, ()),
                        )
                blocks.append(replace(block, items=tuple(items)))
            filled.append(replace(section, blocks=tuple(blocks)))
        return filled

    @classmethod
    def _selection_accepts(
        cls, selection: Mapping[str, object], cand: PoolCandidate, sources: list[Source]
    ) -> bool:
        return bool(cls._feed_match([cand], selection, sources))

    @staticmethod
    def _feed_match(
        pool: list[PoolCandidate], section: Mapping[str, object], sources: list[Source]
    ) -> list[PoolCandidate]:
        """Step 1: the section's aliases plus tags, or all linked sources.

        A section and a block's `selection` use the same vocabulary, written
        either under `feed` (the canonical form) or at the top level (older
        layouts). One normaliser reads both, so neither shape can drift.
        """
        feed = _feed_of(section)
        if feed.all_sources:
            matched = list(pool)
        else:
            wanted = {
                s.alias
                for s in sources
                if s.alias in feed.aliases
                or not feed.tags.isdisjoint(tag.casefold() for tag in s.tags)
            }
            matched = [cand for cand in pool if cand.ref.source_alias in wanted]
        return matched

    async def _header(
        self,
        *,
        profile: Profile,
        sources: list[Source],
        pool: list[PoolCandidate],
        now: datetime,
    ) -> tuple[int, date, dict[str, dict[str, object]]]:
        """The edition's number, date and source snapshot. Reads only."""
        number = await self._reads.next_edition_number(profile.id)
        pool_by_source: dict[str, list[ItemRef]] = {}
        for cand in pool:
            pool_by_source.setdefault(cand.ref.source_alias, []).append(cand.ref)
        frozen_sources: dict[str, dict[str, object]] = {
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
        return number, _local_date(now, profile.schedule), frozen_sources
