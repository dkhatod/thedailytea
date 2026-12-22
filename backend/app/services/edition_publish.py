"""Turning a decided paper into rows (docs/composition-engine.md; ADR-0197).

`ComposeService` decides; this module writes what it decided, in the one order that
keeps an edition readable at every instant: the edition (counters and geometry
included — `editions` is append-only, never updated after insert), its page
plans, the reader's precompressed plan slices, its items, its cuts, then its seen
rows.

The columns a row holds are `edition_rows`'; the statements are the repositories'. This
module never commits: the caller (worker, test) owns the transaction, so a failure
un-writes nothing twice.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from app.repositories.editions import EditionWriteRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.plan_wire import EditionPlanWireRepo
from app.services.artifact_manifest import (
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    build_artifact_manifest,
)
from app.services.composer_record import check_binding
from app.services.reader_plan import wire_artifacts

if TYPE_CHECKING:
    from app.services.composed import Composed


async def write_edition(
    writes: EditionWriteRepo, composed: Composed, *, page_plans: EditionPagePlanRepo
) -> uuid.UUID:
    """Write a decided edition, and refuse a version whose plan is not stored.

    `composed.page_plans` is a curated edition's per-frame plans (ADR-0089 §3). They are
    written in this same transaction and in this same call, so an edition can never exist
    with a `curated` version and no plan to draw. The gzip-9 bytes and strong ETags the
    reader fetches (`edition_plan_wire`, ADR-0197) are computed here, once at publish.
    """
    check_binding(composed.composer_version, composed.composer_plan, composed.page_plans)
    plans = composed.page_plans or {}
    wire_rows = [
        {
            "frame_id": frame_id,
            "page_n": page_n,
            "gzip": artifact.gzip,
            "etag": artifact.etag,
        }
        for frame_id, plan in plans.items()
        for page_n, artifact in wire_artifacts(plan).items()
    ]
    manifest = build_artifact_manifest(
        style_snapshot=composed.frozen_layout,
        source_snapshot=composed.frozen_sources,
        composition_version=composed.composer_version,
        plan_schema_version=PLAN_SCHEMA_VERSION,
        renderer_version=RENDERER_VERSION,
        page_plans=plans,
        wire_artifacts=wire_rows,
        fonts=composed.font_records,
    )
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
        cut_window_count=composed.window_cuts,
        cut_seen_count=composed.seen_cuts,
        page_count=composed.page_count,
        plan_schema_version=PLAN_SCHEMA_VERSION,
        renderer_version=RENDERER_VERSION,
        artifact_manifest=manifest,
    )
    if plans:
        await page_plans.add(edition_id=composed.edition_id, plans=plans)
        await EditionPlanWireRepo.beside(page_plans).add_wire(
            edition_id=composed.edition_id,
            artifacts=wire_rows,
        )
    await writes.add_items(composed.item_rows)
    await writes.add_cuts(composed.cut_rows)
    await writes.record_qualifications(
        user_id=composed.user_id,
        profile_id=composed.profile_id,
        edition_id=composed.edition_id,
        evidence_key=composed.evaluation_key,
        rows=[*composed.item_rows, *composed.cut_rows],
    )
    return composed.edition_id
