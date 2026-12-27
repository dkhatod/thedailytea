"""Retention policy contracts (docs/data-model.md §8)."""

from __future__ import annotations

import inspect

from app.core.retention import (
    DEFAULT_RETENTION_MODE,
    RETENTION_CLASSES,
    RETENTION_HORIZON_YEARS,
    RETENTION_MODES,
    RETENTION_REGISTRY,
    RETENTION_ROOTS,
    WORKING_MATERIAL,
    version_eligible_for_cleanup,
)
from app.models import Base
from app.services.artifact_contract import RETENTION_MODES as MANIFEST_RETENTION_MODES


def test_policy_tables_and_roots_exist_in_schema() -> None:
    tables = Base.tables
    class_tables = {table for policy in RETENTION_CLASSES for table in policy.tables}
    assert class_tables <= set(tables)
    assert set(RETENTION_REGISTRY) <= class_tables
    for root in RETENTION_ROOTS:
        assert root.table in tables
        if root.document_column is not None:
            assert root.document_column in tables[root.table].c
    assert {root.name for root in RETENTION_ROOTS} >= {
        "edition",
        "manifest",
        "printed_inclusion",
        "publication_receipt",
        "qualification_evidence",
        "clipping",
        "notebook_entry",
        "note_source",
    }
    assert any(root.document_column == "artifact_manifest" for root in RETENTION_ROOTS)


def test_modes_match_owner_policy_and_ten_year_horizon() -> None:
    modes = {mode.name: mode for mode in RETENTION_MODES}
    assert set(modes) == {"smart_clean", "permanent"}
    assert DEFAULT_RETENTION_MODE == "smart_clean"
    assert modes["smart_clean"].default is True
    assert modes["permanent"].default is False
    assert modes["smart_clean"].aggressive_pruning is True
    assert modes["permanent"].aggressive_pruning is False
    assert all(mode.compression_and_dedupe for mode in RETENTION_MODES)
    assert RETENTION_HORIZON_YEARS == 10
    assert set(modes) == MANIFEST_RETENTION_MODES


def test_retention_classes_keep_roots_and_bound_smart_clean() -> None:
    classes = {policy.name: policy for policy in RETENTION_CLASSES}
    keepsake = classes["keepsake_root"]
    provenance = classes["pinned_provenance"]
    working = classes["working_material"]
    ephemera = classes["operational_ephemera"]
    assert keepsake.smart_clean == keepsake.permanent == "never_prune"
    assert provenance.smart_clean == provenance.permanent == "never_prune"
    assert working.smart_clean == "eligible"
    assert working.permanent == "never_prune"
    assert ephemera.smart_clean == ephemera.permanent == "expire"
    assert set(keepsake.tables) >= {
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
    }
    assert set(provenance.tables) == {"items", "sources", "source_runs"}


def test_working_material_has_no_latest_revision_privilege() -> None:
    assert WORKING_MATERIAL.latest_revision_protected is False
    assert set(WORKING_MATERIAL.eligible_when) == {
        "unreferenced",
        "unpinned",
        "outside_compose_floor",
        "past_grace",
    }
    assert WORKING_MATERIAL.prune_last_version_as_whole_item is True
    assert WORKING_MATERIAL.compose_race_retry == "once_on_23503"
    assert "is_latest" not in inspect.signature(version_eligible_for_cleanup).parameters
    assert version_eligible_for_cleanup("smart_clean", pinned=False, within_compose_floor=False)
    assert not version_eligible_for_cleanup("smart_clean", pinned=True, within_compose_floor=False)
    assert not version_eligible_for_cleanup("smart_clean", pinned=False, within_compose_floor=True)
    assert not version_eligible_for_cleanup("permanent", pinned=False, within_compose_floor=False)
