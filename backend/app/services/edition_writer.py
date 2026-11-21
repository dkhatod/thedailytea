"""Turning a decided paper into rows (docs/composition.md §7).

`ComposeService` decides; this module writes what it decided, in the one order that
keeps an edition readable at every instant: the edition, its page plans, its items, its
cuts, its seen rows, then the counters and the geometry.

The columns a row holds are `edition_rows`'; the statements are the repositories'. This
module never commits: the caller (worker, test) owns the transaction, so a failure
un-writes nothing twice.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from app.repositories.editions import EditionWriteRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.services.composer_record import check_binding

if TYPE_CHECKING:
    from app.services.compose import Composed


async def write_edition(
    writes: EditionWriteRepo, composed: Composed, *, page_plans: EditionPagePlanRepo
) -> uuid.UUID:
    """Write a decided edition, and refuse a version whose plan is not stored.

    `composed.page_plans` is a curated edition's per-frame plans (ADR-0089 §3). They are
    written in this same transaction and in this same call, so an edition can never exist
    with a `curated` version and no plan to draw.
    """
    check_binding(composed.composer_version, composed.composer_plan, composed.page_plans)
    await writes.insert_edition(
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
        composer_plan=composed.composer_plan,
        composer_reasons=composed.composer_reasons,
    )
    if composed.page_plans:
        await page_plans.add(edition_id=composed.edition_id, plans=composed.page_plans)
    await writes.add_items(composed.item_rows)
    await writes.add_cuts(composed.cut_rows)
    await writes.mark_seen(composed.seen_rows)
    await writes.set_cut_counts(
        edition_id=composed.edition_id,
        window_cuts=composed.window_cuts,
        seen_cuts=composed.seen_cuts,
    )
    await writes.set_layout(
        edition_id=composed.edition_id,
        page_count=composed.page_count,
        geometry=composed.geometry,
        type_spec=composed.type_spec,
    )
    return composed.edition_id

