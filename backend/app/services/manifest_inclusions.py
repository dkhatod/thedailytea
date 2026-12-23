"""Compact manifest provenance anchors derived from edition item rows."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.services.curated_compose import CuratedPlans


def inclusion_rows(
    *, rows: list[dict[str, object]], plans: CuratedPlans
) -> list[dict[str, object]]:
    facts_by_version = {
        str(facts.version_id): (item_id, str(facts.source_id))
        for item_id, facts in plans.facts.items()
    }
    out: list[dict[str, object]] = []
    for row in rows:
        version_id = str(row["item_version_id"])
        item_id, source_id = facts_by_version[version_id]
        out.append(
            {
                "item_version_id": version_id,
                "item_id": item_id,
                "source_id": source_id,
                "group": row["rundown_group"],
                "position": row["position"],
                "reasons": row["reasons"],
            }
        )
    return out
