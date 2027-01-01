"""Retention policy registry (docs/data-model.md §8; dec-storage-retention-modes-2026-12-23)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

PolicyAction = Literal["never_prune", "eligible", "expire"]
RetentionEdge = Literal["restrict", "set_null"]
RetentionModeName = Literal["smart_clean", "permanent"]


@dataclass(frozen=True)
class PinRule:
    table: str
    edge: RetentionEdge
    root: str

    @property
    def pins_version(self) -> bool:
        return self.edge == "restrict"


PIN_RULES: tuple[PinRule, ...] = (
    PinRule("edition_items", "restrict", "edition"),
    PinRule("edition_cuts", "set_null", "edition_evidence"),
    PinRule("item_highlights", "restrict", "clipping"),
    PinRule("note_sources", "restrict", "note"),
    PinRule("qualifications", "restrict", "qualification_evidence"),
)

RETENTION_REGISTRY: frozenset[str] = frozenset(rule.table for rule in PIN_RULES)
VERSION_PINS: frozenset[str] = frozenset(rule.table for rule in PIN_RULES if rule.pins_version)


@dataclass(frozen=True)
class RetentionRoot:
    name: str
    table: str
    document_column: str | None = None


RETENTION_ROOTS: tuple[RetentionRoot, ...] = (
    RetentionRoot("edition", "editions"),
    RetentionRoot("manifest", "editions", "artifact_manifest"),
    RetentionRoot("printed_inclusion", "edition_items"),
    RetentionRoot("cut_evidence", "edition_cuts"),
    RetentionRoot("publication_receipt", "publication_requests"),
    RetentionRoot("page_plan", "edition_page_plans"),
    RetentionRoot("page_wire", "edition_plan_wire"),
    RetentionRoot("edition_picture", "edition_pictures"),
    RetentionRoot("qualification_evidence", "qualifications"),
    RetentionRoot("qualification_match", "qualification_matches"),
    RetentionRoot("clipping", "item_highlights"),
    RetentionRoot("notebook_entry", "notes"),
    RetentionRoot("note_mark", "note_marks"),
    RetentionRoot("note_aside_mark", "note_aside_marks"),
    RetentionRoot("note_source", "note_sources"),
    RetentionRoot("provenance_item", "items"),
    RetentionRoot("provenance_source", "sources"),
    RetentionRoot("provenance_run", "source_runs"),
)


@dataclass(frozen=True)
class RetentionMode:
    name: RetentionModeName
    default: bool
    aggressive_pruning: bool
    compression_and_dedupe: bool


RETENTION_MODES: tuple[RetentionMode, ...] = (
    RetentionMode("smart_clean", True, True, True),
    RetentionMode("permanent", False, False, True),
)
DEFAULT_RETENTION_MODE: RetentionModeName = "smart_clean"
RETENTION_HORIZON_YEARS = 10


@dataclass(frozen=True)
class RetentionClass:
    name: str
    smart_clean: PolicyAction
    permanent: PolicyAction
    tables: tuple[str, ...]


RETENTION_CLASSES: tuple[RetentionClass, ...] = (
    RetentionClass(
        "keepsake_root",
        "never_prune",
        "never_prune",
        (
            "editions",
            "edition_items",
            "edition_cuts",
            "edition_page_plans",
            "edition_pictures",
            "edition_plan_wire",
            "publication_requests",
            "qualifications",
            "qualification_matches",
            "item_highlights",
            "notes",
            "note_marks",
            "note_aside_marks",
            "note_sources",
        ),
    ),
    RetentionClass(
        "pinned_provenance",
        "never_prune",
        "never_prune",
        ("items", "sources", "source_runs"),
    ),
    RetentionClass(
        "working_material",
        "eligible",
        "never_prune",
        ("item_versions",),
    ),
    RetentionClass(
        "operational_ephemera",
        "expire",
        "expire",
        (
            "sessions",
            "auth_throttle",
            "connection_states",
            "job_requests",
            "jobs",
            "worker_heartbeat",
        ),
    ),
)


@dataclass(frozen=True)
class WorkingMaterialPolicy:
    latest_revision_protected: bool
    eligible_when: tuple[str, ...]
    prune_last_version_as_whole_item: bool
    compose_race_retry: str


WORKING_MATERIAL: WorkingMaterialPolicy = WorkingMaterialPolicy(
    latest_revision_protected=False,
    eligible_when=("unreferenced", "unpinned", "outside_compose_floor", "past_grace"),
    prune_last_version_as_whole_item=True,
    compose_race_retry="once_on_23503",
)


def version_eligible_for_cleanup(
    mode: RetentionModeName, *, pinned: bool, within_compose_floor: bool
) -> bool:
    if pinned or within_compose_floor:
        return False
    return mode == "smart_clean"
