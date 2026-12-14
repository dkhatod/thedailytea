"""The retention registry (docs/extension-seams.md §2 item 4).

Retention prunes `item_versions` that no edition references
(docs/data-model.md §8). A table that references `item_versions` pins the
versions it points at, so retention must not purge them. Every such table is
listed here.

`test_retention.py` fails when the registry and the schema disagree — a fast
check against the migrations, and a slow check against live Postgres — so a
feature cannot let retention delete saved or shared items.

`item_versions` landed in the baseline migration (c3d4e5f6a7b8) together
with the two tables that reference it: `edition_items` (RESTRICT — an edition
pins its items) and `edition_cuts` (SET NULL — cut records survive pool
pruning, docs/schema.md §3.4).
"""

from __future__ import annotations

RETENTION_REGISTRY: frozenset[str] = frozenset(
    {
        "edition_items",
        "edition_cuts",
        # A mark in the margin (ADR-0014): the reader wrote it, so pruning the
        # text it points at must not delete their note.
        "item_highlights",
        # A kept source cites one exact version (slice E14); pruning it
        # would repoint the citation the way the old latest-read did.
        "note_sources",
        # A qualification decision references its exact evaluated version
        # (slice B3); pruning it would orphan the evidence of the decision.
        "qualifications",
    }
)
