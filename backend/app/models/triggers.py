from __future__ import annotations

SET_UPDATED_AT_TABLES: tuple[str, ...] = (
    "users",
    "papers",
    "paper_sections",
    "paper_source_routes",
    "paper_section_graphs",
    "sources",
    "source_state",
    "connections",
    "recipes",
    "item_highlights",
    "notes",
    "reader_prefs",
    "jobs",
    "instance_settings",
    "instance_secrets",
)

POINTER_UPDATE_EXCEPTIONS: dict[str, tuple[str, ...]] = {
    "item_versions": ("source_run_id",),
    "edition_cuts": ("item_version_id", "source_id"),
    "qualifications": ("edition_id",),
}

APPEND_GUARD_TABLES: tuple[str, ...] = (
    "editions",
    "item_versions",
    "edition_cuts",
    "edition_items",
    "edition_page_plans",
    "edition_pictures",
    "edition_plan_wire",
    "publication_requests",
    "qualifications",
    "qualification_matches",
)


def set_updated_at_trigger_name(table: str) -> str:
    return f"{table}_set_updated_at"


def append_guard_trigger_name(table: str) -> str:
    return f"{table}_append_guard"
