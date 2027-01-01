"""Bound the work from a prolific source before building item facts."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from app.repositories.edition_pool import PoolCandidate
from app.repositories.edition_sources import Source
from app.services.curated_facts import _left_out as _left_out

SOURCE_POOL_CAP = 40


def cap_source_pool(
    candidates: Sequence[PoolCandidate], sources: Sequence[Source]
) -> tuple[list[PoolCandidate], list[dict[str, object]]]:
    """Keep each source's newest versions; record every excluded item without guessing its desk."""
    grouped: dict[uuid.UUID, list[PoolCandidate]] = {}
    for candidate in candidates:
        grouped.setdefault(candidate.source_id, []).append(candidate)
    kept_ids: set[uuid.UUID] = set()
    excluded: list[dict[str, object]] = []
    priorities = {source.source_id: source.priority for source in sources}
    for source_id, items in grouped.items():
        ordered = sorted(
            items,
            key=lambda item: (
                item.ref.published_at or item.ref.first_seen_at,
                priorities.get(source_id, 0),
                str(item.ref.item_id),
            ),
            reverse=True,
        )
        kept_ids.update(item.ref.item_id for item in ordered[:SOURCE_POOL_CAP])
        overflow = ordered[SOURCE_POOL_CAP:]
        excluded.extend(
            _left_out(item, "pool.source_cap", source_id=str(source_id), count=len(overflow))
            for item in overflow
        )
    return [item for item in candidates if item.ref.item_id in kept_ids], excluded
