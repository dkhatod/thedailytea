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

The mechanism this pass shares with the release of a duplicate cut (ADR-0056) —
`Revised`, the one extra solve, the target search, the reasons an item prints
with — lives in `revision.py`. This module owns the rule for which cut is a
hand-back, and when a new paper counts as progress.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import tzinfo

from app.composition.arrange import CUT_MOVED_FOR_SPACE, CUT_UNPLACEABLE, LayoutPlan
from app.composition.items import Pending, block_item
from app.composition.layout import BlockItem, BlockSpec, solve
from app.composition.layout import Section as LayoutSection
from app.composition.pipeline import CutReason
from app.composition.revision import (
    Revised,
    placed_entry,
    refuse,
    resettle,
    stored_reasons,
    target_block,
)
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec
from app.repositories.editions import PoolCandidate

#: A shed story may be offered again only when a section ran out of paper. A cap,
#: a seen row, a claim or the ceiling is not recoverable (ADR-0052 rule 1).
REASONS = frozenset({"front_page", "budget"})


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
        target = _later_target(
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
        added[(cut.item_version_id, block_key)] = placed_entry(
            cand, section_key, block_key, windows
        )
    if not additions:
        return refuse(plan, cut_rows, sections, pending)

    settled = resettle(
        sections,
        additions,
        solver=solve,
        geometry=geometry,
        type_spec=type_spec,
        timezone=timezone,
        overflow=overflow,
        allow_ceiling_loss=allow_ceiling_loss,
    )
    if settled is None:
        # The hand-back would push the paper past the ceiling. The paper keeps the
        # plan it had; a growth it cannot afford is refused.
        return refuse(plan, cut_rows, sections, pending)
    extended_sections, second = settled
    recovered = {
        version
        for version, _section in added
        if version in {placement.item_version_id for placement in second.placements}
    }
    if not recovered or len(second.placements) <= len(plan.placements):
        # Refused: the shed cuts stand and the item stays unseen, so a later
        # edition tries again (ADR-0052 rule 3).
        return refuse(plan, cut_rows, sections, pending)
    pending.update({key: entry for key, entry in added.items() if key[0] in recovered})
    return Revised(
        plan=second,
        cut_rows=drop_claim_rows(cut_rows, recovered),
        sections=extended_sections,
        pending=pending,
    )


def _later_target(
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

    The section choice is this pass's rule: one direction, and only a section whose
    feed already matched the item's version, so the window and the feed are the
    section's own (ADR-0052). Which blocks of a section take it is
    `target_block`'s answer.
    """
    for section in list(sections)[after + 1 :]:
        if cand.ref.item_version_id not in matched.get(section.key, set()):
            continue
        block_key = target_block(section, cand, specs, additions, own_kind_only=own_type_only)
        if block_key is not None:
            return section.key, block_key
    return None


def drop_claim_rows(
    rows: list[dict[str, object]], recovered: set[uuid.UUID]
) -> list[dict[str, object]]:
    """Drop a "claimed by section" row for a story that printed here instead."""

    def claimed_elsewhere(row: dict[str, object]) -> bool:
        if row.get("item_version_id") not in recovered:
            return False
        return bool(stored_reasons(row, CutReason.CLAIMED_BY_SECTION))

    return [row for row in rows if not claimed_elsewhere(row)]
