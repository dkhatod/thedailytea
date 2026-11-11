"""A contents block: the rows it reserves, and the entries it names (ADR-0045,
ADR-0053).

Contents is not a second selection. It points at stories the paper prints in
full, in the order their own section ranked them, and it does that in two reads:

1. **reserve** — before the solve, give each contents block the rows its cap
   implies. The rows are a layout fact, so they cannot move when the paper's own
   answers arrive.
2. **fill** — name the entries. Once from the selection (before the solve) and
   once from the placements (after it), because the first read cannot name a
   story a later section caught.
3. **refresh** — re-solve with the second fill, and accept the new paper only
   when every story kept its page, block and row. A pointer is never worth a
   story.

`story_rows` is the check that makes step 3 safe: it compares where the stories
sit, ignoring the pointer rows themselves.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import tzinfo

from app.composition.errors import EditionPageLimitError
from app.composition.items import Candidate, Pending, block_item
from app.composition.layout import (
    Block,
    BlockItem,
    BlockSpec,
    LayoutPlan,
    solve,
)
from app.composition.layout import (
    Section as LayoutSection,
)
from app.composition.page_bounds import POINTER_MAX_LINES
from app.composition.pipeline import ItemRef
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec

# How many pointers a contents block takes when it names no `max` (ADR-0045).
# A front-page contents line is a handful of names, not a second index.
POINTERS = 5


def _by_key(specs: Sequence[BlockSpec]) -> dict[str, BlockSpec]:
    return {spec.key: spec for spec in specs}


def reserve(
    sections: Sequence[LayoutSection],
    *,
    specs: Mapping[str, tuple[BlockSpec, ...]],
    matched: Mapping[str, set[uuid.UUID]],
) -> list[LayoutSection]:
    """Give every contents block the rows it reserves (ADR-0053).

    The reservation is the authored cap times the pointer's maximum lines, and
    it depends on layout facts only: the cap, and whether each named section
    matched any item at all. A section that matched nothing can never take a
    placement hand-back either — recovery requires the version to be in that
    section's matched set — so collapsing to zero rows cannot bring back the
    page-opening loop the reservation removes.
    """
    reserved: list[LayoutSection] = []
    for section in sections:
        block_specs = _by_key(specs.get(section.key, ()))
        blocks: list[Block] = []
        for block in section.blocks:
            spec = block_specs.get(block.key)
            if block.look != "contents" or spec is None:
                blocks.append(block)
                continue
            limit = spec.max_items if spec.max_items is not None else POINTERS
            reachable = any(matched.get(key) for key in spec.from_sections)
            rows = limit * POINTER_MAX_LINES if limit > 0 and reachable else 0
            blocks.append(replace(block, reserved_rows=rows))
        reserved.append(replace(section, blocks=tuple(blocks)))
    return reserved


def fill(
    sections: Sequence[LayoutSection],
    *,
    specs: Mapping[str, tuple[BlockSpec, ...]],
    selected: Mapping[str, Sequence[ItemRef]],
    cand_by_version: Mapping[uuid.UUID, Candidate],
    pending: Pending,
    source_name: Mapping[uuid.UUID, str],
) -> list[LayoutSection]:
    """Point each contents block at stories the paper prints in full.

    The entries are not a second selection (ADR-0045 §3): they are the items the
    named sections already decided to print, in the order they were ranked,
    filtered by the block's tags and capped by its `max`. The page letter is
    resolved after the layout, not here.
    """
    # The reasons the target's own section recorded, copied onto the pointer row
    # so the edition can explain why the pointer prints at all.
    reasons_by_version = {version: entry[2] for (version, _block), entry in pending.items()}
    filled: list[LayoutSection] = []
    for section in sections:
        block_specs = _by_key(specs.get(section.key, ()))
        blocks: list[Block] = []
        for block in section.blocks:
            spec = block_specs.get(block.key)
            if block.look != "contents" or spec is None:
                blocks.append(block)
                continue
            items: list[BlockItem] = []
            seen: set[uuid.UUID] = set()
            wanted = {tag.casefold() for tag in spec.tags}
            limit = spec.max_items if spec.max_items is not None else POINTERS
            for key in spec.from_sections:
                for ref in selected.get(key, ()):
                    if len(items) >= limit:
                        break
                    if ref.item_version_id in seen:
                        continue
                    cand = cand_by_version.get(ref.item_version_id)
                    if cand is None:
                        continue
                    if wanted and wanted.isdisjoint(_tags(cand)):
                        continue
                    items.append(block_item(cand, source_name))
                    seen.add(ref.item_version_id)
                    pending[(ref.item_version_id, block.key)] = (
                        ref,
                        section.key,
                        reasons_by_version.get(ref.item_version_id, ()),
                    )
            blocks.append(replace(block, items=tuple(items)))
        filled.append(replace(section, blocks=tuple(blocks)))
    return filled


def _tags(cand: Candidate) -> set[str]:
    """The item's own tags, casefolded, for a block that names some."""
    tags = cand.payload.get("tags")
    if not isinstance(tags, list):
        return set()
    return {tag.casefold() for tag in tags if isinstance(tag, str)}


def story_rows(
    plan: LayoutPlan, contents: set[tuple[str, str]]
) -> tuple[tuple[str, str, object, str, int], ...]:
    """Where each printed story sits, ignoring the pointer rows themselves."""
    return tuple(
        (
            placement.section_key,
            placement.block_key,
            placement.item_version_id,
            placement.page,
            placement.row,
        )
        for placement in plan.placements
        if (placement.section_key, placement.block_key) not in contents
    )


def _pointers(sections: Sequence[LayoutSection]) -> set[tuple[str, str]]:
    """Every contents block, as (section key, block key)."""
    return {
        (section.key, block.key)
        for section in sections
        for block in section.blocks
        if block.look == "contents"
    }


def refresh(
    plan: LayoutPlan,
    *,
    sections: Sequence[LayoutSection],
    specs: Mapping[str, tuple[BlockSpec, ...]],
    cand_by_version: Mapping[uuid.UUID, Candidate],
    pending: Pending,
    source_name: Mapping[uuid.UUID, str],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    timezone: tzinfo | None,
    overflow: bool,
    allow_ceiling_loss: bool = False,
) -> LayoutPlan:
    """Read Contents again from the paper that will print (ADR-0045 §3).

    The first fill reads the selection, so it cannot name a story a later
    section caught. This pass answers from the placements instead, then solves
    once. It accepts the new paper only when every story kept its page, block
    and row: the reserved rows (ADR-0053) should make that true, and a result
    that moves a story is refused rather than shipped.
    """
    contents = _pointers(sections)
    if not contents:
        return plan
    printed: dict[str, list[ItemRef]] = {}
    seen: set[uuid.UUID] = set()
    for placement in plan.placements:
        if (placement.section_key, placement.block_key) in contents:
            continue
        if placement.item_version_id in seen:
            continue
        entry = pending.get((placement.item_version_id, placement.block_key))
        if entry is None:
            continue
        seen.add(placement.item_version_id)
        printed.setdefault(placement.section_key, []).append(entry[0])
    refreshed = fill(
        sections,
        specs=specs,
        selected=printed,
        cand_by_version=cand_by_version,
        pending=pending,
        source_name=source_name,
    )
    if refreshed == list(sections):
        return plan
    try:
        second = solve(
            sections=tuple(refreshed),
            geometry=geometry,
            type_spec=type_spec,
            timezone=timezone,
            overflow=overflow,
            allow_ceiling_loss=allow_ceiling_loss,
        )
    except EditionPageLimitError:
        return plan
    if story_rows(plan, contents) != story_rows(second, contents):
        # The entries moved a story, so the reservation did not hold. Keep the
        # paper that printed rather than trade a story for a pointer.
        return plan
    return second
