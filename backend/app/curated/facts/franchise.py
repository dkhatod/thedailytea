"""One franchise is one identity, from stated media relations and never from titles.

The AniList plugin states a `PARENT` edge beside an episode; its media id names the
parent record. `canonical_id` returns that parent's series id for a child and keeps
the row's own id when no parent is stated. Two language titles of one show therefore
share one facts identity before the editor groups them into one block (amendment 18).
The second real caller is `editor.dedup.catalog_key`, which merges catalogue records
across accounts; neither caller reads a title string.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.facts import EntryRelation

#: Only a stated parent names a larger franchise. Side stories, sequels and
#: adaptations are relations, but they do not promote a child over its parent.
PARENT = "PARENT"


def canonical_id(series_id: str | None, relations: Sequence[EntryRelation]) -> str | None:
    """The parent's series id when stated, else the row's own series id."""
    if not series_id:
        return None
    parents = sorted(
        relation.media_id
        for relation in relations
        if relation.relation_type.strip().upper() == PARENT and relation.media_id > 0
    )
    if not parents:
        return series_id
    prefix, separator, _ = series_id.partition(":")
    return f"{prefix}{separator}{parents[0]}" if separator else str(parents[0])


__all__ = ["PARENT", "canonical_id"]
