"""Resolving an edition item's frozen source alias to its snapshot label and id."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def matched_alias(reasons: Sequence[object]) -> str | None:
    """The alias the matched_feed reason names, or None."""
    for reason in reasons:
        if not isinstance(reason, Mapping) or reason.get("code") != "matched_feed":
            continue
        params = reason.get("params")
        alias = params.get("alias") if isinstance(params, Mapping) else None
        return alias if isinstance(alias, str) and alias else None
    return None


def source_name(reasons: Sequence[object], frozen_sources: Mapping[str, object]) -> str | None:
    """The source's display name via the matched_feed reason (ADR-0010)."""
    alias = matched_alias(reasons)
    if alias is None:
        return None
    source = frozen_sources.get(alias)
    if isinstance(source, Mapping) and isinstance(source.get("name"), str):
        return source["name"]
    return alias


def source_id_of(reasons: Sequence[object], frozen_sources: Mapping[str, object]) -> str | None:
    """The frozen snapshot's stable source id for this item (slice D/G2).

    Identity comes from the snapshot frozen at compose - never from
    matching today's names or aliases, which a reused alias or rename
    would silently reassign to a different outlet.
    """
    alias = matched_alias(reasons)
    if alias is None:
        return None
    source = frozen_sources.get(alias)
    if isinstance(source, Mapping) and isinstance(source.get("source_id"), str):
        return source["source_id"]
    return None
