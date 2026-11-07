"""The hand-back: a shed story gets one more section (ADR-0052).

A claim comes from selection, but only a placement may keep it. When a section
runs out of paper the walk cuts the story `cut_moved_for_space`, and that cut is
the only kind this module may release: a cap, a seen row, a claim or the paper's
ceiling is a decision, not an accident of geometry.

The release is deliberately small, so it stays cheap and reviewable:

- **one direction** — the story is offered only to sections *after* the one that
  shed it, so a section never loses its coverage to a later arrival;
- **one offer per item** — bounded work, and the same answer every run;
- **one target block** — the first block of the first later section whose feed
  already matched the item, whose media fits it, and whose authored cap has room;
- **one extra solve** — the paper is re-solved once with every accepted story in
  place, and the caller keeps that paper only if the story really printed.

Two cuts are recoverable, and they differ in what the target must be:

- `cut_moved_for_space` — the paper had no room. Any later block that matched the
  item may print it.
- `cut_unplaceable` — no page could hold that item in *that* block's look. Only a
  block of the item's own kind is a different answer, because the same kind of
  block would refuse it identically.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import tzinfo

from app.composition.arrange import CUT_MOVED_FOR_SPACE, CUT_UNPLACEABLE, LayoutPlan, reason
from app.composition.errors import EditionPageLimitError
from app.composition.items import Pending, block_item
from app.composition.layout import BlockItem, BlockSpec, solve
from app.composition.layout import Section as LayoutSection
from app.composition.pipeline import CutReason
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec
from app.core.papers import DEFAULT_WINDOW
from app.repositories.editions import PoolCandidate

#: A shed story may be offered again only when a section ran out of paper. A cap,
#: a seen row, a claim or the ceiling is not recoverable (ADR-0052 rule 1).
REASONS = frozenset({"front_page", "budget"})


@dataclass(frozen=True, slots=True)
class Revised:
    """What a post-solve pass decided: the paper, and the rows that follow it.

    Two passes revise a solved paper — the hand-back (ADR-0052) and the release of
    a duplicate cut that guarded nothing (ADR-0056) — and both answer the same
    question: did the paper gain the story it was offered, without losing one it
    already had? They return the same shape, so the caller reads either the same
    way.
    """

    plan: LayoutPlan
    #: New rows for the items that printed here, or did not.
    cut_rows: list[dict[str, object]]
    #: The sections the paper was solved from, recovered items included.
    sections: list[LayoutSection]
    #: The same `pending` map the caller passed, with the recovered items added.
    pending: Pending


def recover(
    *,
    plan: LayoutPlan,
    cut_rows: list[dict[str, object]],
    sections: Sequence[LayoutSection],
    pending: Pending,
    matched: Mapping[str, set[uuid.UUID]],
    windows: Mapping[str, str],
    specs: Mapping[str, tuple[BlockSpec, ...]],
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    source_name: Mapping[uuid.UUID, str],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    timezone: tzinfo | None,
    overflow: bool,
    allow_ceiling_loss: bool = False,
) -> Revised:
    """Offer each story a section shed for space to the first later section.

    The shed item is appended **after** the receiving section's own stories, so
    that section never loses its coverage to a hand-back, and it prints with no
    marker in the reader's view. One extra solve, so the work is bounded and
    deterministic; recovery does not chain past that one section (ADR-0052).
    """
    order = {section.key: index for index, section in enumerate(sections)}
    printed = {placement.item_version_id for placement in plan.placements}
    additions: dict[tuple[str, str], list[BlockItem]] = {}
    added: Pending = {}
    offered: set[uuid.UUID] = set()
    for cut in plan.cuts:
        if cut.params.get("partial"):
            continue
        space_cut = cut.code == CUT_MOVED_FOR_SPACE and cut.params.get("reason") in REASONS
        unplaceable = cut.code == CUT_UNPLACEABLE
        if not (space_cut or unplaceable):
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
        target = _target(
            cand=cand,
            after=order[claimant],
            sections=sections,
            matched=matched,
            specs=specs,
            additions=additions,
            own_type_only=unplaceable,
        )
        if target is None:
            continue
        section_key, block_key = target
        additions.setdefault((section_key, block_key), []).append(block_item(cand, source_name))
        added[(cut.item_version_id, block_key)] = (
            cand.ref,
            section_key,
            (
                reason("matched_feed", alias=cand.ref.source_alias, block=block_key),
                reason("within_window", window=windows.get(section_key, DEFAULT_WINDOW)),
                reason("unseen"),
            ),
        )
    if not additions:
        return Revised(plan=plan, cut_rows=cut_rows, sections=list(sections), pending=pending)

    extended_sections = [extend(section, additions) for section in sections]
    try:
        second = solve(
            sections=tuple(extended_sections),
            geometry=geometry,
            type_spec=type_spec,
            timezone=timezone,
            overflow=overflow,
            allow_ceiling_loss=allow_ceiling_loss,
        )
    except EditionPageLimitError:
        # The hand-back would push the paper past the ceiling. The paper keeps the
        # plan it had; a growth it cannot afford is refused.
        return Revised(plan=plan, cut_rows=cut_rows, sections=list(sections), pending=pending)
    recovered = {
        version
        for version, _section in added
        if version in {placement.item_version_id for placement in second.placements}
    }
    if not recovered or len(second.placements) <= len(plan.placements):
        # Refused: the shed cuts stand and the item stays unseen, so a later
        # edition tries again (ADR-0052 rule 3).
        return Revised(plan=plan, cut_rows=cut_rows, sections=list(sections), pending=pending)
    pending.update({key: entry for key, entry in added.items() if key[0] in recovered})
    return Revised(
        plan=second,
        cut_rows=drop_claim_rows(cut_rows, recovered),
        sections=extended_sections,
        pending=pending,
    )


def extend(
    section: LayoutSection, additions: Mapping[tuple[str, str], list[BlockItem]]
) -> LayoutSection:
    """One section with the recovered items appended after its own.

    Appending, never inserting: a pass that adds a story may not reorder the
    section's own reading order (ADR-0052).
    """
    blocks = tuple(
        replace(block, items=(*block.items, *additions[(section.key, block.key)]))
        if (section.key, block.key) in additions
        else block
        for block in section.blocks
    )
    return replace(section, blocks=blocks)


def _target(
    *,
    cand: PoolCandidate,
    after: int,
    sections: Sequence[LayoutSection],
    matched: Mapping[str, set[uuid.UUID]],
    specs: Mapping[str, tuple[BlockSpec, ...]],
    additions: Mapping[tuple[str, str], list[BlockItem]],
    own_type_only: bool = False,
) -> tuple[str, str] | None:
    """The first later section, and its first block, that would take the item.

    A section must already have matched the item's version, so the window and the
    feed are the section's own; a contents block never takes an item from its own
    section (ADR-0045), and a typed block takes only its type.
    """
    for section in list(sections)[after + 1 :]:
        if cand.ref.item_version_id not in matched.get(section.key, set()):
            continue
        caps = {spec.key: spec.max_items for spec in specs.get(section.key, ())}
        for block in section.blocks:
            if block.look == "contents":
                continue
            if block.media is not None and block.media != cand.item_type:
                continue
            if own_type_only and block.media != cand.item_type:
                # The block that failed could not hold this item. Only a block of
                # the item's own kind is a different look worth one more try: a
                # text block would refuse it again (ADR-0052).
                continue
            cap = caps.get(block.key)
            if (
                cap is not None
                and len(block.items) + len(additions.get((section.key, block.key), [])) >= cap
            ):
                # An authored cap is editorial capacity, not a page budget: a
                # hand-back may use spare room, never room the author reserved
                # away.
                continue
            return section.key, block.key
    return None


def drop_claim_rows(
    rows: list[dict[str, object]], recovered: set[uuid.UUID]
) -> list[dict[str, object]]:
    """Drop a "claimed by section" row for a story that printed here instead."""

    def claimed_elsewhere(row: dict[str, object]) -> bool:
        if row.get("item_version_id") not in recovered:
            return False
        reasons = row.get("reasons")
        return isinstance(reasons, list) and any(
            isinstance(reason_, dict) and reason_.get("code") == CutReason.CLAIMED_BY_SECTION
            for reason_ in reasons
        )

    return [row for row in rows if not claimed_elsewhere(row)]
