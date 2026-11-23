"""The per-source picture repetition a single item cannot state.

A picture in three or more distinct posts of one source is that source's furniture, not
the writer's section break. The count is a fact about the *pool*, so the caller computes it
once and passes it in: this layer holds no global state and reads no repository.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from app.curated.contracts.facts import BodyEditKind

from .pictures import lead_picture, photo_key

#: How many posts of one source must carry the same picture before it is furniture.
SOURCE_FURNITURE_POSTS = 3

SourcePictures = Mapping[str, Mapping[str, int]]


def source_picture_posts(versions: Iterable[Any]) -> dict[str, dict[str, int]]:
    """The furniture counts: source id to picture key to distinct posts that carry it.

    Only pictures at or above `SOURCE_FURNITURE_POSTS` are returned. A version appears
    once per source and picture however many times the picture occurs inside its body.
    """
    seen: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for version in versions:
        payload = version.payload if hasattr(version, "payload") else {}
        urls: list[str] = []
        lead = lead_picture(payload)
        if lead is not None and lead.url:
            urls.append(lead.url)
        body = payload.get("body") if isinstance(payload, dict) else None
        if isinstance(body, list):
            urls.extend(
                entry["url"]
                for entry in body
                if isinstance(entry, dict)
                and entry.get("kind") == "image"
                and isinstance(entry.get("url"), str)
                and entry["url"]
            )
        for key in {photo_key(url) for url in urls}:
            if key:
                seen[version.source_id][key].add(version.item_id)
    # The closed set is small: a source's repeated logos, faces and section rules.
    return {
        source: {
            key: len(items)
            for key, items in pictures.items()
            if len(items) >= SOURCE_FURNITURE_POSTS
        }
        for source, pictures in seen.items()
    }


def without_source_furniture(
    payload: Any, *, source_id: str, source_pictures: SourcePictures
) -> tuple[dict[str, Any], tuple[tuple[BodyEditKind, str], ...]]:
    """The payload without its source's furniture pictures, and one edit each.

    Removing them from the payload *before* the adapter reads it means a repeated lead
    leaves no divider behind and no body copy is promoted in its place. One edit per
    removed occurrence keeps the record truthful; the address is the source's own.
    """
    if not isinstance(payload, dict) or not source_pictures.get(source_id):
        return (dict(payload) if isinstance(payload, dict) else {}), ()
    furniture = source_pictures[source_id]
    edits: list[tuple[BodyEditKind, str]] = []
    stripped = dict(payload)
    image = stripped.get("image")
    if (
        isinstance(image, dict)
        and isinstance(image.get("url"), str)
        and photo_key(image["url"]) in furniture
    ):
        edits.append(("source_furniture", image["url"]))
        stripped["image"] = None
    body = stripped.get("body")
    if isinstance(body, list):
        kept: list[Any] = []
        for entry in body:
            if (
                isinstance(entry, dict)
                and entry.get("kind") == "image"
                and isinstance(entry.get("url"), str)
                and photo_key(entry["url"]) in furniture
            ):
                edits.append(("source_furniture", entry["url"]))
                continue
            kept.append(entry)
        stripped["body"] = kept
    return stripped, tuple(edits)


def is_lead_divider(url: str | None, edits: tuple[tuple[str, str], ...]) -> bool:
    """Whether the item's own picture is one of the author's repeated dividers."""
    return bool(url) and any(kind == "author_divider" and text == url for kind, text in edits)
