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
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import tzinfo

from app.composition.arrange import LayoutPlan, reason
from app.composition.errors import EditionPageLimitError
from app.composition.items import Pending, block_item
from app.composition.layout import BlockItem, BlockSpec, solve
from app.composition.layout import Section as LayoutSection
from app.composition.pipeline import CutReason
from app.composition.recovery import Revised, extend
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec
from app.core.papers import DEFAULT_WINDOW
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
        if not isinstance(version, uuid.UUID) or not _is_duplicate(row):
            continue
        url = _duplicate_url(row)
        if url is None or url in printed_urls:
            continue
        section_key = row.get("section_key")
        section = by_key.get(section_key) if isinstance(section_key, str) else None
        cand = cand_by_version.get(version)
        if section is None or cand is None:
            continue
        block_key = _target(section, cand, specs, additions)
        if block_key is None:
            continue
        additions.setdefault((section.key, block_key), []).append(block_item(cand, source_name))
        released[version] = (section.key, block_key)
        rows.append(row)
    if not released:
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
        # The paper is already at the ceiling. A story it cannot afford is not
        # worth a page it does not have.
        return Revised(plan=plan, cut_rows=cut_rows, sections=list(sections), pending=pending)

    after = {placement.item_version_id for placement in second.placements}
    before = {placement.item_version_id for placement in plan.placements}
    if not set(released) <= after or not before <= after:
        # Either the story still does not fit, or something that printed left the
        # paper to make room. Both are refusals: this pass never trades a story.
        return Revised(plan=plan, cut_rows=cut_rows, sections=list(sections), pending=pending)

    for version, (section_key, block_key) in released.items():
        cand = cand_by_version[version]
        pending[(version, block_key)] = (
            cand.ref,
            section_key,
            (
                reason("matched_feed", alias=cand.ref.source_alias, block=block_key),
                reason("within_window", window=windows.get(section_key, DEFAULT_WINDOW)),
                reason("unseen"),
            ),
        )
    return Revised(
        plan=second,
        cut_rows=[row for row in cut_rows if row not in rows],
        sections=extended_sections,
        pending=pending,
    )


def _is_duplicate(row: Mapping[str, object]) -> bool:
    reasons = row.get("reasons")
    return isinstance(reasons, list) and any(
        isinstance(item, Mapping) and item.get("code") == DUPLICATE for item in reasons
    )


def _duplicate_url(row: Mapping[str, object]) -> str | None:
    """The canonical URL a duplicate row names, or None when it names none."""
    reasons = row.get("reasons")
    for item in reasons if isinstance(reasons, list) else []:
        if (
            isinstance(item, Mapping)
            and item.get("code") == DUPLICATE
            and isinstance(item.get("params"), Mapping)
        ):
            url = item["params"].get("canonical_url")  # type: ignore[union-attr]
            if isinstance(url, str):
                return url
    return None


def _target(
    section: LayoutSection,
    cand: PoolCandidate,
    specs: Mapping[str, tuple[BlockSpec, ...]],
    additions: Mapping[tuple[str, str], list[BlockItem]],
) -> str | None:
    """The first block of this section that would take the item back.

    The budget is the block's authored `max`: an authored cap is editorial
    capacity, so a released item may use spare room but never room the author
    reserved away (ADR-0052). A contents block takes no items from its own
    section (ADR-0045), and a typed block takes only its own type.
    """
    caps = {spec.key: spec.max_items for spec in specs.get(section.key, ())}
    for block in section.blocks:
        if block.look == "contents":
            continue
        if block.media is not None and block.media != cand.item_type:
            continue
        cap = caps.get(block.key)
        if (
            cap is not None
            and len(block.items) + len(additions.get((section.key, block.key), [])) >= cap
        ):
            continue
        return block.key
    return None
