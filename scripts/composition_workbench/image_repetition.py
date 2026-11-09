"""Composition-only rules for repeated source images.

The source body is never edited. A caller may derive a body with repeated
image identities removed, and the removed occurrences stay in an audit.
"""
from __future__ import annotations

import re
from urllib.parse import unquote, urlsplit, urlunsplit


def image_identity(url: str) -> str:
    """A stable identity for a repeated image occurrence.

    Substack serves the same asset through transform prefixes. Decode the
    embedded URL and ignore query/fragment so a resize does not make a repeat
    look new. Ordinary URLs keep their host and path.
    """
    value = str(url or "").strip()
    proxy = re.search(r"/image/fetch/.*?/(https?%3A%2F%2F.+)$", value, re.I)
    if proxy:
        value = unquote(proxy.group(1))
    parts = urlsplit(value)
    return urlunsplit((parts.scheme.casefold(), parts.netloc.casefold(), parts.path, "", ""))


def dedupe_image_blocks(body) -> tuple[list[dict], list[dict]]:
    """Keep the first occurrence of each image identity; report later ones."""
    seen: dict[str, int] = {}
    kept: list[dict] = []
    removed: list[dict] = []
    for index, block in enumerate(body):
        if block.get("kind") == "image" and block.get("url"):
            identity = image_identity(str(block["url"]))
            if identity in seen:
                removed.append({
                    "index": index,
                    "first_index": seen[identity],
                    "url": block["url"],
                    "identity": identity,
                })
                continue
            seen[identity] = index
        kept.append(block)
    return kept, removed
