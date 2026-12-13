"""Edition composition: the run, and the order of its phases.

See docs/composition.md §2, §6, §7, TASK-DK0003 and ADR-0054.

`ComposeService.compose()` is `persist(plan())`. One `compose()` call is ONE
transaction:

- `SELECT ... FOR UPDATE` on the profile row serialises composes of one paper
  (rule E: edition numbers are sequential and never reused),
- the phases run in the order below,
- the edition, its items, its cuts and the new seen rows are written together; a
  failure rolls back everything (no half-written editions).

The phases, in the order `plan()` runs them:

1. **reads** — the profile (locked for a compose, read-only for a preview), its
   sources, the pool, the seen set; the header, the clock and the source names
   are resolved once here and passed down.
2. **selection** (`app.services.selection`) — one pass in layout order: feed
   match, claim pre-filter, `select()` (window, seen, duplicate, cap), rank, cap,
   blocks. Returns `Selected`.
3. **contents, reserved** (`app.composition.contents.reserve`) — the rows each
   Contents block owns, from layout facts only (ADR-0053).
4. **contents, first fill** — pointers at the stories selection decided to print.
5. **solve** (`app.composition.plan.solve`) — the page, once, for the whole paper.
6. **the hand-back** (`app.composition.recovery`) — a story a section shed for
   space gets one more section, and the paper is solved once more (ADR-0052).
7. **the release** (`app.composition.release`) — a `duplicate_of` cut whose URL the
   paper prints nowhere is offered back to its own section, once, and kept only
   when it prints without displacing a story (ADR-0056).
8. **contents, refresh** — pointers at the stories the paper really prints, and a
   paper that moves a story is refused (ADR-0045 §3).
9. **the rows** (`app.services.edition_writer`) — items, cuts, seen rows.

Compose does not move `next_compose_at`: the scheduler owns it
(`app.services.scheduler`), so a manual edition leaves the schedule alone.

Persistence lives in `app.repositories.editions` (`EditionReadRepo` /
`EditionWriteRepo`); the column values live in `edition_writer`, and the
repository owns the statements. The service never commits: the caller (worker,
tests) owns the transaction. Determinism: `now` is injected once per compose and
used everywhere.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.arrange import CUT_MOVED_FOR_SPACE, reason
from app.composition.contents import fill, refresh, reserve
from app.composition.layout import (
    geometry_from_layout,
    pages_of,
    solve,
    type_spec_from_layout,
)
from app.composition.pipeline import (
    CutReason,
)
from app.composition.recovery import Revised, recover
from app.composition.release import release_duplicates
from app.composition.sketch import sketch_pool
from app.core.schedule import parse_timezone
from app.repositories.editions import (
    EditionReadRepo,
    EditionWriteRepo,
    PoolCandidate,
    Profile,
)
from app.repositories.errors import NotFoundError
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.profiles import ProfileRepository
from app.services import curated_compose
from app.services.compose_sections import quiet_notes, section_fill
from app.services.edition_header import edition_header
from app.services.edition_rows import cut_row, item_row
from app.services.edition_writer import write_edition
from app.services.selection import Selected, select_sections

logger = logging.getLogger("app.services.compose")

COMPOSER_VERSION = "8"

# Global per-edition ceiling (docs/composition.md §2 step 7): editions stay
# finite. Sections without a cap show everything eligible, up to this.
MAX_ITEMS_PER_EDITION = 200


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
    # Stories a sketch had to leave off the paper's last page. A real compose
    # refuses this (`EditionPageLimitError`); a shape reports it, because the
    # answer to "how full could this be" may honestly be "fuller than the paper".
    ceiling_cuts: int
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
    # The engine's plan, stored beside the layout the reader draws (ADR-0082,
    # ADR-0089 §4). The legacy engine keeps none, and that absence is what makes
    # `composer_version` a checkable claim instead of a label.
    composer_plan: Mapping[str, object] | None = None
    # A curated edition's page plans, one per frame (ADR-0089 §3). They are written
    # with the edition and never updated; the legacy engine keeps none, because its
    # page is `frozen_layout`.
    page_plans: Mapping[str, Mapping[str, object]] | None = None
    # Why this edition's engine composed it, as `{kind, code, params}`. A
    # fallback records `composer` / `fell-back` here; a new engine that composed
    # the paper records nothing, because the plan is its record.
    composer_reasons: tuple[Mapping[str, object], ...] = ()
    # Fingerprint of the effective inputs this edition was decided under
    # (layout + per-source priority): the evidence key its qualification
    # decisions are stored under (slice B3). "" = not fingerprinted (direct
    # constructions in tests/tools write no decisions).
    evaluation_key: str = ""

    @property
    def item_version_ids(self) -> tuple[uuid.UUID, ...]:
        """The versions the page prints, in no particular order."""
        return tuple(
            version
            for version in (row.get("item_version_id") for row in self.item_rows)
            if isinstance(version, uuid.UUID)
        )


PROBE_PAGES = 1
"""The pages a preview draws for a section that has no length.

One page is the smallest unit that still shows a shape: a rule, a headline and
the columns under it. Four would show more, but four pages of invented type is a
paper nobody asked to read, so the preview states the number it used and invites
a length instead of guessing big.
"""


def _probe_pages(layout: Mapping[str, object], *, subject: str | None) -> Mapping[str, object]:
    """The draft, with the asked-about section given a page if it has no length.

    Only the subject is probed: a section the reader cannot see the question for
    keeps the length it authored, because a proof must not quietly re-shape the
    paper around it.
    """
    if subject is None:
        return layout
    sections = layout.get("sections")
    if not isinstance(sections, Sequence):
        return layout
    schema = layout.get("schema", 1)
    schema = schema if isinstance(schema, int) else 1
    probed: list[object] = []
    changed = False
    for section in sections:
        if (
            isinstance(section, Mapping)
            and section.get("key") == subject
            and pages_of(section, schema) is None
        ):
            section = {**section, "pages": PROBE_PAGES}
            changed = True
        probed.append(section)
    if not changed:
        return layout
    return {**layout, "sections": probed}


async def _owner_timezone(session: AsyncSession, profile: Profile) -> tzinfo | None:
    """The owner's timezone, so the agenda groups by their day (design §5.6).

    `users.timezone` is the authority, read through the already-scoped
    repository. A profile's schedule copy may be stale; it is no longer read.
    The answer is frozen with the edition: a past edition never re-groups.
    """
    try:
        name = await ProfileRepository(session, user_id=profile.user_id).owner_timezone()
        return parse_timezone(name)
    except (NotFoundError, ValueError):
        return None


def evaluation_key(
    frozen_layout: Mapping[str, object], frozen_sources: Mapping[str, object]
) -> str:
    """Fingerprint of the inputs this decision was made under (slice B3).

    Layout plus each source's identity and priority — the per-paper choices
    a reader can change between editions. Volatile snapshot fields (pool
    freshness, paywall counts) are excluded: they describe the material,
    not the instructions, and including them would mint a new key for
    unchanged instructions every day.
    """
    sources = {
        alias: {"source_id": entry.get("source_id"), "priority": entry.get("priority")}
        for alias, entry in sorted(frozen_sources.items())
        if isinstance(entry, Mapping)
    }
    payload = json.dumps(
        {"layout": frozen_layout, "sources": sources},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class ComposeService:
    """Composes one edition for one paper. The session's transaction is the
    caller's; `compose()` writes everything and returns the edition id."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._reads = EditionReadRepo(session)
        self._writes = EditionWriteRepo(session)

    @property
    def reads(self) -> EditionReadRepo:
        """The compose reads."""
        return self._reads

    async def compose(
        self,
        profile_id: uuid.UUID,
        *,
        now: datetime,
        trigger: str,
        request_key: str | None = None,
    ) -> uuid.UUID:
        """Compose one edition and write it.

        `request_key` names the publication act (the worker passes its job
        id): a retry of the same act returns the prior edition instead of
        printing a second issue (slice C). Without a key, every call is its
        own act, as before.
        """
        return await self.persist(
            await self.plan(profile_id, now=now, trigger=trigger), request_key=request_key
        )

    async def plan(
        self,
        profile_id: uuid.UUID,
        *,
        now: datetime,
        trigger: str,
        layout: Mapping[str, object] | None = None,
        fullest: bool = False,
        sketch: bool = False,
        subject: str | None = None,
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

        `subject` is the section the preview asks about. Both questions are
        questions about one section, so only that section loses the window and
        the seen set, and only that section sees the sketch's copies; every
        other section prints what the paper prints today (TASK-DK0180). Without
        a subject there is no question, and the preview is the paper.
        """
        profile = (
            await self._reads.lock_profile(profile_id)
            if layout is None
            else await self._reads.read_profile(profile_id)
        )
        user_id = profile.user_id
        # The paper selects the engine (ADR-0089 §1). A curated paper's draft layout is
        # a legacy document the engine does not read, so a preview that carries one
        # keeps composing the layout it is editing until step 6 replaces that surface;
        # a compose, and a preview of the paper as it stands, go to the curated engine.
        if profile.composer == curated_compose.CURATED and layout is None:
            return await self._curated(profile, now=now, trigger=trigger)
        layout = profile.layout if layout is None else layout
        if fullest or sketch:
            # Both questions are about one section, and a section with no length
            # has no allowance to fill. Probe it at one page and let the note say
            # so, instead of answering "how full" with "everything you have ever
            # published" (TASK-DK0180).
            layout = _probe_pages(layout, subject=subject)

        sources = await self._reads.load_sources(profile_id=profile_id, user_id=user_id)
        loaded = await self._reads.load_pool(
            profile_id=profile_id,
            user_id=user_id,
            source_ids=[s.source_id for s in sources],
            now=now,
        )
        # The pool holds only what the paper can print. What it refused is a
        # per-source fact, and it is frozen with the edition so a quiet source
        # can say why it was quiet (docs/adr/0070).
        pool = loaded.candidates
        seen_ids, seen_urls = await self._reads.load_seen(profile_id=profile_id, user_id=user_id)
        # A question about one section is asked with that section's supply open
        # and the rest of the paper untouched, so nothing here forgets what the
        # reader has read: `select_sections` opens the subject only.
        # The copies a sketch invented. A preview cannot read their content back
        # from the database — they are not rows — so the plan carries their
        # headline and the reader draws placeholder type in their measured space.
        sketch_versions: frozenset[uuid.UUID] = frozenset()
        copies: list[PoolCandidate] = []
        if sketch and subject is not None:
            real_versions = {cand.ref.item_version_id for cand in pool}
            copies = [
                cand for cand in sketch_pool(pool) if cand.ref.item_version_id not in real_versions
            ]
            sketch_versions = frozenset(cand.ref.item_version_id for cand in copies)
        source_priorities = {s.alias: s.priority for s in sources}
        # The name a brief's source line prints, and the clock the paper is dated
        # by: read once here, so a section, a pointer and a recovered item all
        # see the same answer.
        source_name = {s.source_id: s.name for s in sources}
        timezone = await _owner_timezone(self._session, profile)
        # O(1) candidate lookup: a cut row references the candidate by its
        # version id. A miss is a data invariant violation, not a skip.
        cand_by_version = {cand.ref.item_version_id: cand for cand in (*pool, *copies)}

        edition_id = uuid.uuid4()
        number, local_date, frozen_sources = await edition_header(
            self._reads,
            profile=profile,
            sources=sources,
            pool=pool,
            refused=loaded.refused_counts,
            now=now,
        )

        # INSERTs are collected and flushed with executemany: one round-trip
        # per table, not one per row.
        item_rows: list[dict[str, object]] = []

        # Layout sections are heterogeneous JSON; `dict` (not `dict[str,
        # object]`) keeps the per-key values untyped, as the pipeline expects.
        schema = layout.get("schema", 1)
        schema = schema if isinstance(schema, int) else 1
        type_spec = type_spec_from_layout(layout)
        geometry = geometry_from_layout(layout)

        chosen: Selected = await select_sections(
            profile_id=profile_id,
            user_id=user_id,
            edition_id=edition_id,
            layout=layout,
            schema=schema,
            now=now,
            pool=pool,
            sources=sources,
            cand_by_version=cand_by_version,
            source_priorities=source_priorities,
            seen_ids=seen_ids,
            seen_urls=seen_urls,
            refused=loaded.refused,
            subject=subject if (fullest or sketch) else None,
            copies=copies,
        )
        layout_sections = chosen.sections
        cut_rows = chosen.cut_rows
        pending = chosen.pending
        specs_by_section = chosen.specs
        selected_by_section = chosen.selected
        matched_by_section = chosen.matched
        windows_by_section = chosen.windows
        claimed = chosen.claimed
        available = chosen.available

        # A contents block takes nothing from its own section, so it is filled
        # after every section has selected (ADR-0045 §3): one loop decides what
        # the paper prints, and one pass reads that answer.
        #
        # Its rows are a layout fact before that (ADR-0053): the reservation is
        # fixed, so the entries cannot change the geometry that chose them.
        layout_sections = reserve(
            layout_sections,
            specs=specs_by_section,
            matched=matched_by_section,
        )
        layout_sections = fill(
            layout_sections,
            specs=specs_by_section,
            selected=selected_by_section,
            cand_by_version=cand_by_version,
            pending=pending,
            source_name=source_name,
        )

        # The page is solved last: only the paper as a whole knows where a
        # band ends and which page comes next.
        plan = solve(
            sections=layout_sections,
            geometry=geometry,
            type_spec=type_spec,
            timezone=timezone,
            # The reader's choice: a section past its allowance either cuts the
            # extra stories or prints them at the back (ADR-0047). A preview of
            # one section names itself here, because its excess is not the
            # question: it is cut where a compose would continue it (TASK-DK0181).
            overflow=layout.get("overflow") == "continue",
            allow_ceiling_loss=fullest or sketch,
            no_continue=frozenset({subject}) if (fullest or sketch) and subject else frozenset(),
        )
        # A claim comes from selection, but only a placement may keep it
        # (ADR-0052). One extra solve offers each story a section shed for space
        # to the first later section that can print it.
        recovered: Revised = recover(
            plan=plan,
            cut_rows=cut_rows,
            sections=layout_sections,
            pending=pending,
            matched=matched_by_section,
            windows=windows_by_section,
            specs=specs_by_section,
            cand_by_version=cand_by_version,
            source_name=source_name,
            geometry=geometry,
            type_spec=type_spec,
            timezone=timezone,
            overflow=layout.get("overflow") == "continue",
            allow_ceiling_loss=fullest or sketch,
        )
        plan, cut_rows, layout_sections = (
            recovered.plan,
            recovered.cut_rows,
            recovered.sections,
        )
        # A duplicate cut can guard nothing: selection registered the URL when a
        # section selected the item, and the walk may then shed it, so the twin
        # that would have printed is already gone. One extra solve releases such a
        # twin, and only when nothing that printed has to leave (ADR-0056).
        released: Revised = release_duplicates(
            plan=plan,
            cut_rows=cut_rows,
            sections=layout_sections,
            pending=pending,
            cand_by_version=cand_by_version,
            source_name=source_name,
            specs=specs_by_section,
            windows=windows_by_section,
            geometry=geometry,
            type_spec=type_spec,
            timezone=timezone,
            overflow=layout.get("overflow") == "continue",
            allow_ceiling_loss=fullest or sketch,
        )
        plan, cut_rows, layout_sections = (
            released.plan,
            released.cut_rows,
            released.sections,
        )
        # Contents names the stories the finished paper prints (ADR-0045 §3).
        # The first fill read the selection, so it could not name a story a
        # later section caught; this second read answers from the placements.
        # It is safe because the block's height is reserved: swapping entries
        # cannot move a story, which the check below enforces.
        plan = refresh(
            plan,
            sections=layout_sections,
            specs=specs_by_section,
            cand_by_version=cand_by_version,
            pending=pending,
            source_name=source_name,
            geometry=geometry,
            type_spec=type_spec,
            timezone=timezone,
            overflow=layout.get("overflow") == "continue",
            allow_ceiling_loss=fullest or sketch,
        )
        printed_versions = {placement.item_version_id for placement in plan.placements}
        positions: dict[str, int] = {}
        for placement in plan.placements:
            ref, section_key, reasons = pending[(placement.item_version_id, placement.block_key)]
            position = positions.get(section_key, 0)
            positions[section_key] = position + 1
            row = item_row(
                edition_id=edition_id,
                user_id=user_id,
                section_key=section_key,
                position=position,
                ref=ref,
                reasons=(*reasons, reason("placed_by_block", block=placement.block_key)),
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
                cut_row(
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=section_key,
                    cand=cand_by_version[cut.item_version_id],
                    reasons=(reason(CutReason(cut.code), **cut.params),),
                )
            )

        by_item = {cand.ref.item_id: cand for cand in (*pool, *copies)}
        # `profile_item_seen_canonical_version_pairing`: the watermark's version is
        # NULL exactly when its URL is, mirroring `item_versions`. A `status_event`
        # has no URL, so it is seen by item identity alone — without this, the
        # first edition that prints one cannot be written at all.
        seen_rows: list[dict[str, object]] = [
            {
                "profile_id": profile_id,
                "item_id": item_id,
                "first_edition_id": edition_id,
                "canonical_url": by_item[item_id].ref.canonical_url,
                "canonical_url_version": (
                    1 if by_item[item_id].ref.canonical_url is not None else None
                ),
                "user_id": user_id,
            }
            for item_id in claimed
        ]
        return Composed(
            fill=section_fill(layout, plan, available, chosen.held_back, schema=schema),
            notes=quiet_notes(layout, plan),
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
            window_cuts=len(chosen.window_cut_items),
            seen_cuts=len(chosen.seen_cut_items),
            # A paper prints at least one page even when nothing arrived: the
            # masthead and the honest empty line are still an edition. The
            # `editions_page_count_positive` CHECK says the same thing.
            page_count=max(1, plan.page_count),
            ceiling_cuts=sum(
                1
                for cut in plan.cuts
                if cut.code == CUT_MOVED_FOR_SPACE
                and (cut.params.get("reason") == "ceiling" or cut.params.get("partial") is True)
            ),
            geometry=geometry.to_json(),
            type_spec=type_spec.to_json(),
            evaluation_key=evaluation_key(layout, frozen_sources),
        )

    async def _curated(self, profile: Profile, *, now: datetime, trigger: str) -> Composed:
        """Decide a curated edition, and hand it to the same writer a legacy one uses.

        The engine's refusal is not caught: a curated paper that cannot be printed fails
        the job with its reason (ADR-0089 §2). A legacy edition under a `curated` flag
        would claim an engine that did not draw it, which is worse than no edition.
        """
        run = await curated_compose.CuratedComposeService(
            self._session, user_id=profile.user_id
        ).run(profile, now=now)
        plans = run.plans
        return Composed(
            edition_id=run.edition_id,
            profile_id=profile.id,
            user_id=profile.user_id,
            number=run.number,
            local_date=run.local_date,
            composed_at=now,
            trigger=trigger,
            # A curated edition has no legacy layout to freeze, so it freezes the style
            # it was cut on; `layout_schema` stays NULL because no `schema` key is there.
            frozen_layout=run.frozen_layout,
            frozen_sources=run.frozen_sources,
            composer_version=run.version,
            item_rows=curated_compose.item_rows(
                edition_id=run.edition_id, user_id=profile.user_id, plans=plans
            ),
            # A curated edition cuts nothing and claims no seen item: the editor's own
            # history is its memory (last week's paper and reads), not a watermark.
            cut_rows=[],
            seen_rows=[],
            window_cuts=0,
            seen_cuts=0,
            page_count=run.page_count,
            ceiling_cuts=0,
            geometry={},
            type_spec={},
            composer_plan=curated_compose.composer_plan(plans, run.left_out),
            page_plans=curated_compose.stored_plans(plans),
            evaluation_key=evaluation_key(run.frozen_layout, run.frozen_sources),
        )

    async def persist(
        self, composed: Composed, *, request_key: str | None = None
    ) -> uuid.UUID:
        """Write a decided edition. One transaction, as before: a crash before
        the commit loses the whole edition; the caller commits or rolls back.

        A retry of an already-committed act (same `request_key`) returns the
        prior edition before any write: nothing is written.
        """
        if request_key is not None:
            prior = await self._writes.find_publication(
                user_id=composed.user_id, profile_id=composed.profile_id, request_key=request_key
            )
            if prior is not None:
                return prior
        edition_id = await write_edition(
            self._writes,
            composed,
            page_plans=EditionPagePlanRepo(self._session, user_id=composed.user_id),
        )
        if request_key is not None:
            await self._writes.record_publication(
                user_id=composed.user_id,
                profile_id=composed.profile_id,
                request_key=request_key,
                edition_id=edition_id,
            )
        return edition_id
