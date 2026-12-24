"""Assembling one curated preview's response: rows, fill and the read-only ledger."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import Any, cast

from app.curated.contracts.style import Style
from app.schemas.edition_item import EditionItemEntry
from app.schemas.editions import EditionPreviewResponse, QuietSection, SectionFill
from app.services.composed import Composed
from app.services.decision_ledger import build_ledger


def build_preview_response(
    *,
    style: Style,
    composed: Composed,
    profile_id: uuid.UUID,
    mode: str,
    ms: int,
    frame_id: str,
    plan: Mapping[str, object] | None,
    fill: list[dict[str, object]],
    quiet: list[dict[str, object]],
    rows: Sequence[tuple[EditionItemEntry, str | None]],
) -> EditionPreviewResponse:
    """The preview body from the decided paper; the ledger projects the same rows."""
    why = build_ledger(
        [
            {**entry.model_dump(mode="json"), "item_source_id": source_id}
            for entry, source_id in rows
        ],
        frozen_layout=composed.frozen_layout,
        frozen_sources=composed.frozen_sources,
        style=style,
    )
    return EditionPreviewResponse(
        id="",
        profile_id=str(profile_id),
        number=0,
        local_date=composed.local_date,
        composed_at=composed.composed_at,
        status="preview",
        frozen_layout=cast("dict[str, Any]", composed.frozen_layout),
        frozen_sources=cast("dict[str, Any]", composed.frozen_sources),
        cut_window_count=composed.window_cuts,
        cut_seen_count=composed.seen_cuts,
        items=[entry for entry, _ in rows],
        quiet_sections=cast("list[QuietSection]", quiet),
        notes=[],
        page_count=composed.page_count,
        geometry=cast("dict[str, Any]", composed.geometry),
        type_spec=cast("dict[str, Any]", composed.type_spec),
        composer_version=composed.composer_version,
        plan_index_rows=None,
        ms=ms,
        mode=mode,
        fill=cast("list[SectionFill]", fill),
        page_ceiling=composed.page_count,
        ceiling_cuts=composed.ceiling_cuts,
        page_plans={frame_id: plan} if plan is not None else None,
        why=why,
    )
