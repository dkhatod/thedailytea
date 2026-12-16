"""Selection: what each section takes, before any page exists (docs/composition.md §2).

One pass, in layout order, and the order is the rule: a section sees the claims of
the sections before it. For each section this module matches the feed
(`composition.feed`), pre-filters claimed items, runs `pipeline.select` (window,
seen, duplicate, cap), ranks, applies the cap and the blocks, and records the
claims and the left-out rows.

Nothing here knows about pages. The solve happens after every section has
answered, because only the whole paper knows where a band ends — and because a
section's cap is editorial capacity, not a page budget.

Two rules that look like details and are not:

- **A claim comes from selection**; a hand-back may keep it (ADR-0052). So the
  claim map this returns is the input to recovery, not the final answer.
- **A teaser does not claim its item.** A brief or rail entry is a pointer to a
  story, not the story (docs/page-contract.md §3), so the full story can still
  print elsewhere in the same edition.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import cast

from app.composition.arrange import Block, BlockSpec, blocks_of, reason
from app.composition.feed import feed_of, matches
from app.composition.items import Pending, block_item
from app.composition.layout import BlockItem, pages_of
from app.composition.layout import Section as LayoutSection
from app.composition.pipeline import (
    CutReason,
    CutRecord,
    SectionSpec,
    select,
    window_delta,
)
from app.core.item_ref import ItemRef
from app.core.papers import DEFAULT_WINDOW
from app.core.paywall import HeldBack, Verdict, classify, verdict
from app.rankers import RankContext, get_ranker
from app.repositories.editions import PoolCandidate, Source
from app.services.archive import fill as fill_archive
from app.services.edition_rows import cut_row

# Global per-edition ceiling (docs/composition.md §2 step 7): editions stay
# finite. Sections without a cap show everything eligible, up to this.
MAX_ITEMS_PER_EDITION = 200


def selection_accepts(
    selection: Mapping[str, object], cand: PoolCandidate, sources: list[Source]
) -> bool:
    """Would this one candidate's source satisfy that selector?"""
    return bool(matches([cand], selection, sources))


@dataclass(frozen=True, slots=True)
class Selected:
    """What selection decided, before any page exists.

    One section has answered per entry: the items it prints, the rows it left
    out, the blocks it filled, and the reasons each row will carry. The solve and
    the hand-back read this; nothing here depends on where a page ends.
    """

    sections: list[LayoutSection]
    cut_rows: list[dict[str, object]]
    pending: Pending
    #: What each section's feed could reach, per version (the hand-back's test).
    matched: dict[str, set[uuid.UUID]]
    #: The window each section asked for, by key.
    windows: dict[str, str]
    #: What each section selected, for the contents pass (ADR-0045 §3).
    selected: dict[str, list[ItemRef]]
    #: The authored spec of each block, so a later pass need not re-read the file.
    specs: dict[str, tuple[BlockSpec, ...]]
    #: What each section could print that day, before cap and pages (TASK-DK0123).
    available: dict[str, int]
    #: The refused posts each section's own rules reached, by source (ADR-0070).
    held_back: dict[str, tuple[HeldBack, ...]]
    #: The section that claimed each item, for the seen rows.
    claimed: dict[uuid.UUID, str]
    window_cut_items: set[uuid.UUID]
    seen_cut_items: set[uuid.UUID]


def _reached_ids(
    supply: Sequence[PoolCandidate],
    *,
    section: Mapping[str, object],
    block_specs: Sequence[BlockSpec],
    sources: Sequence[Source],
) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
    """Which of these candidates a section reaches (docs/composition.md §2 step 1).

    Returns the section's own feed match, and the wider set it reaches once its
    blocks' own selections are added. A block can choose sources outside the
    section defaults; only linked sources are in the supply, and each block is
    filtered again when assigned, so those extra candidates cannot leak.
    """
    own = {cand.ref.item_version_id for cand in matches(supply, section, sources)}
    every = set(own)
    for block_spec in block_specs:
        if block_spec.look == "contents":
            continue
        if not feed_of(block_spec.selection).all_sources:
            every.update(
                cand.ref.item_version_id for cand in matches(supply, block_spec.selection, sources)
            )
    return own, every


def _held_back(
    refused: Sequence[PoolCandidate],
    *,
    sources: Sequence[Source],
    opened: bool,
    cutoff: datetime,
    seen_ids: frozenset[uuid.UUID],
    seen_urls: frozenset[str],
) -> tuple[HeldBack, ...]:
    """The refused posts one section would have considered, by source.

    `opened` is the preview's question about this section: it turns the window
    and the seen set off there, exactly as it does for the section's supply, so
    the count and the fill line describe the same pool.
    """
    counts: dict[str, list[int]] = {}
    for cand in refused:
        if not opened:
            if cand.ref.clock < cutoff:
                continue
            if cand.ref.item_id in seen_ids:
                continue
            if cand.ref.canonical_url is not None and cand.ref.canonical_url in seen_urls:
                continue
        one = counts.setdefault(cand.ref.source_alias, [0, 0])
        if verdict(classify(cand.payload)) is Verdict.REFUSED_PAID:
            one[0] += 1
        else:
            one[1] += 1
    names = {source.alias: source.name for source in sources}
    return tuple(
        HeldBack(
            source=alias,
            name=names.get(alias, alias),
            paid=paid,
            unverified=unverified,
        )
        for alias, (paid, unverified) in sorted(counts.items())
    )


def block_priority(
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
        selection = block.selection if not feed_of(block.selection).all_sources else section
        return selection_accepts(selection, cand_by_version[ref.item_version_id], sources)

    for block in specs:
        for ref in items:
            if ref.item_version_id not in used and accepts(block, ref):
                reservations[block.key] = ref.item_version_id
                used.add(ref.item_version_id)
                ordered.append(ref)
                break
    for block in specs:
        remaining = (
            None if block.max_items is None else block.max_items - int(block.key in reservations)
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


def blocks_for_section(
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
        selection = spec.selection if not feed_of(spec.selection).all_sources else section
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
            if not selection_accepts(selection, cand, sources):
                continue
            taken.append(block_item(cand, source_name))
            assigned.add(ref.item_version_id)
        blocks.append(
            Block(
                key=spec.key,
                items=tuple(taken),
                media=spec.media,
                style=spec.style,
                look=spec.look,
                width=spec.width,
                # The reader's size, carried through: without it the walk sees a
                # block that never asked to be bounded (ADR-0044).
                height=spec.height,
            )
        )
    return blocks


async def select_sections(
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    layout: Mapping[str, object],
    schema: int,
    now: datetime,
    pool: list[PoolCandidate],
    sources: list[Source],
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    source_priorities: Mapping[str, int],
    seen_ids: frozenset[uuid.UUID],
    seen_urls: frozenset[str],
    refused: Sequence[PoolCandidate] = (),
    subject: str | None = None,
    copies: Sequence[PoolCandidate] = (),
) -> Selected:
    """Walk the layout once and decide what every section takes.

    One pass, in layout order, for a reason: a section sees the claims of the
    sections before it (docs/composition.md §2). Feed match, claim
    pre-filter, `select()` (window, seen, duplicate, cap), rank, claim — and
    the items go to their blocks. Nothing here knows about pages: the solve
    happens after every section has answered, because only the whole paper
    knows where a band ends.

    The outputs are all the *later* passes need: the sections to solve, the
    left-out rows, the pending placements (with the reasons each row will
    carry), the blocks a contents pass reads, and the counts the edition
    stores.

    `refused` is what the paywall gate turned away (docs/adr/0070). It is read
    for one purpose: to count, per section, the posts that section's own feed,
    window and seen set would have considered. Nothing here places one.

    `subject` is the one section a preview asks a question about, and `copies`
    are the samples a sketch invented for it. Only that section loses the
    window and the seen set, and only that section sees the copies: every other
    section prints what the paper prints today. A preview used to open every
    section at once, so one section with no length could drag the paper into the
    page ceiling and answer a question nobody asked (TASK-DK0180).
    """
    # Layout sections are heterogeneous JSON; `dict` (not `dict[str,
    # object]`) keeps the per-key values untyped, as the pipeline expects.
    sections = cast("Sequence[dict]", layout.get("sections") or [])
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
    cut_rows: list[dict[str, object]] = []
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
    # What each section would have considered but for its paywall proof
    # (ADR-0070): scoped exactly like the pool above, so the count answers the
    # question the fill reading asks.
    held_back: dict[str, tuple[HeldBack, ...]] = {}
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
        # The question a preview asks is about one section (TASK-DK0180), so
        # the samples a sketch invented reach this section and no other.
        opened = key == subject
        supply = [*pool, *copies] if opened and copies else pool
        section_matched_ids, matched_ids = _reached_ids(
            supply, section=section, block_specs=block_specs, sources=sources
        )
        matched = [cand for cand in supply if cand.ref.item_version_id in matched_ids]
        # What this section would have considered but for its paywall proof
        # (ADR-0070). Same scope as the pool: this section's feed, this
        # section's window, and the paper's seen set, so a post that is old or
        # already printed is not reported as held back from this section.
        refused_reached = _reached_ids(
            refused, section=section, block_specs=block_specs, sources=sources
        )[1]
        refused_here = [cand for cand in refused if cand.ref.item_version_id in refused_reached]
        held_back[key] = _held_back(
            refused_here,
            sources=sources,
            opened=opened,
            cutoff=now - window_delta(spec.window),
            seen_ids=seen_ids,
            seen_urls=seen_urls,
        )
        matched_by_section[key] = set(matched_ids)
        windows_by_section[key] = spec.window
        for cand in matched:
            if cand.ref.item_id in claimed:
                cut_rows.append(
                    cut_row(
                        edition_id=edition_id,
                        user_id=user_id,
                        section_key=key,
                        cand=cand,
                        reasons=(
                            reason(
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

        # The subject's question is about what the section *could* hold, so it
        # is asked with what the reader has already read set aside. Every other
        # section keeps both the window and the seen set (TASK-DK0180).
        seen_here = frozenset() if opened else seen_ids
        seen_urls_here = frozenset() if opened else seen_urls
        if included_total >= MAX_ITEMS_PER_EDITION:
            selection = select(
                section=spec,
                pool=[],
                seen=frozenset(),
                seen_canonical_urls=frozenset(),
                now=now,
                ignore_window=opened,
            )
        else:
            selection = select(
                section=replace(spec, cap=None),
                pool=ordered,
                seen=seen_here,
                seen_canonical_urls=seen_urls_here,
                now=now,
                ignore_window=opened,
            )
        reservations: dict[str, uuid.UUID] = {}
        if spec.cap is not None:
            ordered_items, reservations = block_priority(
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
                cut_row(
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=key,
                    cand=cand,
                    reasons=(reason(cut.code, **cut.params),),
                )
            )

        final_included: list[ItemRef] = []
        for ref in selection.included:
            if ref.canonical_url is not None and ref.canonical_url in included_urls:
                cand = cand_by_version[ref.item_version_id]
                cut_rows.append(
                    cut_row(
                        edition_id=edition_id,
                        user_id=user_id,
                        section_key=key,
                        cand=cand,
                        reasons=(reason(CutReason.DUPLICATE_OF, canonical_url=ref.canonical_url),),
                    )
                )
                continue
            final_included.append(ref)

        specs_by_section[key] = blocks_of(section, schema)
        blocks = blocks_for_section(
            section=section,
            schema=schema,
            items=final_included,
            cand_by_version=cand_by_version,
            sources=sources,
            reservations=reservations,
        )
        # A block that printed fewer items than it may hold takes the
        # difference from the archive, when the reader asked (ADR-0059). The
        # fill only appends, so an item the window gave the block keeps its
        # place, and the items it takes stop counting as window cuts: the paper
        # prints them, so "N fell outside the window" must not count them.
        archive = fill_archive(
            spec=spec,
            section=section,
            blocks=blocks,
            specs=specs_by_section[key],
            candidates=ordered,
            cand_by_version=cand_by_version,
            sources=sources,
            seen=seen_ids,
            seen_urls=seen_urls,
            claimed=claimed,
            selected=len(final_included),
            now=now,
        )
        if archive.refs:
            blocks = list(archive.blocks)
            final_included.extend(archive.refs)
            window_cut_items -= archive.item_ids
            included_total += len(archive.refs)
        # A brief or rail entry is a teaser, not the story: it keeps the
        # item eligible for the section that prints it in full
        # (docs/page-contract.md §3). Every other block claims its item.
        teaser_ids: set[uuid.UUID] = set()
        for block in blocks:
            teaser = block.style in ("brief", "rail")
            for held in block.items:
                ref = cand_by_version[held.item_version_id].ref
                # The placement carries which part it is and which blocks it
                # prints, so nothing here duplicates the solver's split.
                pending[(held.item_version_id, block.key)] = (
                    ref,
                    key,
                    (
                        (
                            reason("matched_feed", alias=ref.source_alias)
                            if ref.item_version_id in section_matched_ids
                            else reason("matched_feed", alias=ref.source_alias, block=block.key)
                        ),
                        *(
                            (reason("archive", window=spec.window),)
                            if held.item_version_id in archive.versions
                            else (reason("within_window", window=spec.window),)
                        ),
                        reason("unseen"),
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
                cut_row(
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=key,
                    cand=cand_by_version[ref.item_version_id],
                    reasons=(reason(CutReason.CAP, section=key, block=None),),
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

    return Selected(
        sections=layout_sections,
        cut_rows=cut_rows,
        pending=pending,
        matched=matched_by_section,
        windows=windows_by_section,
        selected=selected_by_section,
        specs=specs_by_section,
        available=available,
        held_back=held_back,
        claimed=claimed,
        window_cut_items=window_cut_items,
        seen_cut_items=seen_cut_items,
    )
