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

from app.curated.contracts.edition_replay import ReplayRecipe, recipe_digest_of
from app.repositories.edition_pictures import EditionPictureRepo
from app.repositories.editions import EditionWriteRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.plan_wire import EditionPlanWireRepo
from app.services.artifact_contract import (
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    ArtifactMissing,
    ManifestInvalid,
    ensure_renderer_supported,
    shipped_assets,
    validate_manifest,
)
from app.services.artifact_manifest import edition_identity
from app.services.artifact_verify import (
    verify_inclusions,
    verify_pinned_assets,
    verify_publish_parts,
    verify_shipped_assets,
)
from app.services.composer_record import check_binding
from app.services.edition_pictures import check_picture_rows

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
    wire_rows = list(composed.wire_rows)
    manifest = composed.artifact_manifest
    if manifest is None:
        raise ValueError("artifact manifest must be built before publication")
    validate_manifest(manifest)
    expected_edition = edition_identity(
        edition_id=composed.edition_id,
        paper_id=composed.profile_id,
        number=composed.number,
        local_date=composed.local_date,
        composed_at=composed.composed_at,
        trigger=composed.trigger,
        scheduled_slot=composed.scheduled_slot,
    )
    if manifest.get("edition") != expected_edition:
        raise ManifestInvalid("edition_mismatch", {})
    ensure_renderer_supported(RENDERER_VERSION, PLAN_SCHEMA_VERSION)
    contracts = manifest.get("contracts")
    if not isinstance(contracts, dict) or (
        contracts.get("renderer_version") != RENDERER_VERSION
        or contracts.get("plan_schema_version") != PLAN_SCHEMA_VERSION
        or contracts.get("composition_version") != composed.composer_version
    ):
        raise ManifestInvalid("contracts_mismatch", {})
    parts_failures = verify_publish_parts(manifest, plans, wire_rows)
    if parts_failures:
        raise ManifestInvalid("parts_mismatch", {"failure": parts_failures[0].code})
    inclusion_failures = verify_inclusions(manifest, composed.inclusions)
    if inclusion_failures:
        raise ManifestInvalid("inclusions_mismatch", {})
    check_picture_rows(plans, composed.picture_rows)
    shipped_failures = verify_shipped_assets(manifest, shipped_assets().root)
    if shipped_failures:
        raise ArtifactMissing(
            "shipped_asset_mismatch", {"asset": shipped_failures[0].asset or "asset"}
        )
    pinned_failures = verify_pinned_assets(manifest, None)
    if pinned_failures:
        raise ArtifactMissing(
            "pinned_asset_unavailable", {"asset": pinned_failures[0].asset or "asset"}
        )
    recipe_payload: dict[str, object] | None = None
    if composed.replay_recipe is not None:
        recipe = ReplayRecipe.model_validate(composed.replay_recipe)
        if recipe.recipe_digest != recipe_digest_of(recipe) or not recipe.identity_digest_ok():
            raise ValueError("replay recipe digest mismatch")
        recipe_payload = {**recipe.body(), "recipe_digest": recipe.recipe_digest}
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
        replay_recipe=recipe_payload,
    )
    if plans:
        await page_plans.add(edition_id=composed.edition_id, plans=plans)
        await EditionPlanWireRepo.beside(page_plans).add_wire(
            edition_id=composed.edition_id,
            artifacts=wire_rows,
        )
    if composed.picture_rows:
        await EditionPictureRepo.beside(page_plans).add(
            edition_id=composed.edition_id, rows=composed.picture_rows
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
