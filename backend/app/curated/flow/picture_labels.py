"""A picture part's editorial labels: is it a still, and what length stands over it."""

from __future__ import annotations

from app.curated.contracts.editorial import format_minutes
from app.curated.contracts.facts import ItemFacts


def is_video(item: ItemFacts | None) -> bool:
    """Whether an item is a video: its still takes a play mark and its length over it (§5)."""
    return item is not None and item.kind == "video"


def length_label_of(item: ItemFacts | None) -> str | None:
    """A still's length over it, as the paper writes it: `18:24`, or None."""
    if item is None or item.length is None:
        return None
    if item.length.unit != "watch":
        return None
    value = format_minutes(item.length.value)
    return f"{value} min" if value else None


__all__ = ["is_video", "length_label_of"]
