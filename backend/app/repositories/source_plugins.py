"""Which plugin each source runs under: what selects a facts adapter.

`EditionReadRepo.load_sources` answers the composer's question — a paper's live sources
with their alias, name, priority and tags, filtered by `enabled` and `NOT muted`. The
curated engine needs one more column of the same row: the **plugin id**, because the
plugin is what tells the facts builder how to read a payload
(`app.curated.facts.ADAPTERS`).

So the live filter keeps its one home in the compose read, and this read adds the column
it does not carry. A second copy of the filter here would be a rule with two homes, and
the two would drift.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence

from sqlalchemy import text

from app.repositories.base import BaseRepository


class SourcePluginRepo(BaseRepository):
    """The plugin id of each of this reader's sources."""

    async def plugins(self, source_ids: Sequence[uuid.UUID]) -> Mapping[uuid.UUID, str]:
        """The plugin id of each source named, and nothing for the others."""
        if not source_ids:
            return {}
        rows = await self.session.execute(
            text(
                "SELECT id, plugin_id FROM sources"
                " WHERE user_id = :user_id AND id = ANY(:ids)"
            ),
            {"user_id": self.user_id, "ids": list(source_ids)},
        )
        return {row["id"]: row["plugin_id"] for row in rows.mappings()}
