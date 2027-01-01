"""Everything one compose decided, before a single row is written."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Composed:
    """Everything one compose decided, before a single row is written.

    `compose()` is `persist(plan())`. A preview stops after `plan()`, so the
    page it draws is the page the scheduler would make, from the same reads and
    the same solver, with no edition, no cut and no seen row written.
    """

    edition_id: uuid.UUID
    profile_id: uuid.UUID
    user_id: uuid.UUID
    number: int
    local_date: date
    composed_at: datetime
    trigger: str
    frozen_layout: Mapping[str, object]
    frozen_sources: Mapping[str, object]
    composer_version: str
    item_rows: list[dict[str, object]]
    cut_rows: list[dict[str, object]]
    window_cuts: int
    seen_cuts: int
    page_count: int
    # why: stories a sketch left off; a real compose refuses · proof3
    ceiling_cuts: int
    geometry: Mapping[str, object]
    type_spec: Mapping[str, object]
    # why: per-section preview fill; stored editions ignore it · proof3
    fill: tuple[Mapping[str, object], ...] = ()
    # why: stored editions keep each quiet section's charged note row · docs/composition-engine.md
    notes: tuple[Mapping[str, object], ...] = ()
    # why: composer_plan is the engine's own plan, stored beside the edition · ADR-0089 §4
    composer_plan: Mapping[str, object] | None = None
    font_records: tuple[Mapping[str, object], ...] = ()
    # why: curated page plans per frame, append-only · proof3
    page_plans: Mapping[str, Mapping[str, object]] | None = None
    # why: qualification evidence input fingerprint · proof3
    evaluation_key: str = ""
    # why: precompressed wire rows computed outside the publication transaction · S2-D
    wire_rows: tuple[Mapping[str, object], ...] = ()
    # why: artifact manifest built with the wire slices before the paper lock · S2-D
    artifact_manifest: Mapping[str, object] | None = None
    picture_rows: tuple[Mapping[str, object], ...] = ()
    # why: intended-slot evidence copied into the frozen manifest · EX-3
    scheduled_slot: datetime | None = None
    # why: manifest inclusions anchor derived provenance by exact ids · EX-3
    inclusions: tuple[Mapping[str, object], ...] = ()
    # why: custody promise in force at publication · owner direction 2026-12-23
    retention: Mapping[str, object] | None = None
    # why: write-once ReplayRecipe v1 frozen with the edition · R1 replay shell
    replay_recipe: Mapping[str, object] | None = None

    @property
    def item_version_ids(self) -> tuple[uuid.UUID, ...]:
        """The versions the page prints, in no particular order."""
        return tuple(
            version
            for version in (row.get("item_version_id") for row in self.item_rows)
            if isinstance(version, uuid.UUID)
        )
