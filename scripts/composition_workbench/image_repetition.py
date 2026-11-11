"""Compatibility wrapper for the workbench's old body-cleaning entry points.

The canonical rules live in `composition_workbench.cleaning`. This module keeps
the earlier function names for the review script and its tests, so there is one
implementation of image identity and one of each rule.
"""
from __future__ import annotations

from .cleaning import CleanPolicy, clean_body, image_identity

__all__ = ["dedupe_image_blocks", "drop_link_stubs", "image_identity"]


def dedupe_image_blocks(
    body: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Remove every occurrence of a repeated image identity."""
    kept, removed = clean_body(
        body,
        item_id="",
        policy=CleanPolicy(drop_link_stubs=False),
    )
    return list(kept), [
        {
            "index": entry.source_index,
            "url": body[entry.source_index].get("url"),
            "identity": entry.params.get("identity"),
            "repeat_count": entry.params.get("repeat_count"),
        }
        for entry in removed
    ]


def drop_link_stubs(body: list[dict]) -> tuple[list[dict], list[dict]]:
    """Remove paragraphs that contain only the attribution text ``(Link)``."""
    kept, removed = clean_body(
        body,
        item_id="",
        policy=CleanPolicy(drop_repeated_images=False),
    )
    return list(kept), [{"index": entry.source_index, "text": "(Link)"} for entry in removed]
