"""Releasing a duplicate cut that guarded nothing (ADR-0056).

The duplicate rule is enforced at **selection** (docs/composition.md §2 step 4),
where the paper is not yet solved: an item whose canonical URL another section
already selected is cut `duplicate_of`. That is the right place for the
accounting — a twin that reached a block would take a slot and could push a
different story out.

It can also cut the only copy. Selection registers a URL when a section *selects*
an item, not when the walk places it. So if that section then sheds the item for
space, the later section's twin was already refused, and the paper prints no copy
at all: the reader is protected from a duplicate the paper never had.

This pass fixes exactly that, after the solve:

1. find `duplicate_of` rows whose canonical URL the paper does not print;
2. offer that item to a block in its own section, respecting the block's cap and
   media;
3. solve **once**;
4. keep the new paper only when the released item prints **and** nothing that
   printed before stopped printing.

Non-goals, on purpose: no chain (a release does not trigger another), no
reordering (items append), and no touching the reader's page budget. A refused
release leaves the paper exactly as it was, which is why a release can never make
a paper worse.

The mechanism this pass shares with the hand-back (ADR-0052) — `Revised`, the one
extra solve, the target search, the reasons an item prints with — lives in
`revision.py`. This module owns the rule for which cut may be released.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import tzinfo

from app.composition.arrange import LayoutPlan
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

#: The stored reason this pass may release, and the row it leaves behind.
DUPLICATE = str(CutReason.DUPLICATE_OF)


def release_duplicates(
    *,
    plan: LayoutPlan,
    cut_rows: list[dict[str, object]],
    sections: Sequence[LayoutSection],
    pending: Pending,
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    source_name: Mapping[uuid.UUID, str],
    specs: Mapping[str, tuple[BlockSpec, ...]],
    windows: Mapping[str, str],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    timezone: tzinfo | None,
    overflow: bool,
    allow_ceiling_loss: bool = False,
) -> Revised:
    """Release duplicate cuts whose URL the paper prints nowhere, once."""
    by_key = {section.key: section for section in sections}
    printed_urls = {
        cand_by_version[placement.item_version_id].ref.canonical_url
        for placement in plan.placements
        if placement.item_version_id in cand_by_version
    }
    additions: dict[tuple[str, str], list[BlockItem]] = {}
    released: dict[uuid.UUID, tuple[str, str]] = {}
    rows: list[dict[str, object]] = []
    for row in cut_rows:
        version = row.get("item_version_id")
        if not isinstance(version, uuid.UUID) or not stored_reasons(row, DUPLICATE):
            continue
        url = _duplicate_url(row)
        if url is None or url in printed_urls:
            continue
        section_key = row.get("section_key")
        section = by_key.get(section_key) if isinstance(section_key, str) else None
        cand = cand_by_version.get(version)
        if section is None or cand is None:
            continue
        block_key = target_block(section, cand, specs, additions)
        if block_key is None:
            continue
        additions.setdefault((section.key, block_key), []).append(block_item(cand, source_name))
        released[version] = (section.key, block_key)
        rows.append(row)
    if not released:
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
        # The paper is already at the ceiling. A story it cannot afford is not
        # worth a page it does not have.
        return refuse(plan, cut_rows, sections, pending)
    extended_sections, second = settled

    after = {placement.item_version_id for placement in second.placements}
    before = {placement.item_version_id for placement in plan.placements}
    if not set(released) <= after or not before <= after:
        # Either the story still does not fit, or something that printed left the
        # paper to make room. Both are refusals: this pass never trades a story.
        return refuse(plan, cut_rows, sections, pending)

    for version, (section_key, block_key) in released.items():
        pending[(version, block_key)] = placed_entry(
            cand_by_version[version], section_key, block_key, windows
        )
    return Revised(
        plan=second,
        cut_rows=[row for row in cut_rows if row not in rows],
        sections=extended_sections,
        pending=pending,
    )


def _duplicate_url(row: Mapping[str, object]) -> str | None:
    """The canonical URL a duplicate row names, or None when it names none."""
    for item in stored_reasons(row, DUPLICATE):
        params = item.get("params")
        url = params.get("canonical_url") if isinstance(params, Mapping) else None
        if isinstance(url, str):
            return url
    return None
