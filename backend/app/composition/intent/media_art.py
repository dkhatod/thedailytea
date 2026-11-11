"""A media item's own art, joined to its body once, before anything reads a block.

A media payload is often only a title, a channel and a thumbnail: its text is the description,
and a description is optional (`TASK-DK0305`). The art is a source fact about an item, so it
becomes the picture block it is and takes the ordinary picture path — floor, charge, `picture.*`.

This lives outside the contract because it is normalisation of the **input**, not one of the five
questions the contract answers: the contract, the plan and the ledger must read one set of blocks,
and that is decided once, here, before the contract sees them.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

#: The kinds whose own `image` is the row's art (`TASK-DK0305`).
MEDIA_KINDS: Final[frozenset[str]] = frozenset({"video", "audio", "podcast"})


def with_media_art(material: Mapping[str, Any]) -> Mapping[str, Any]:
    """The material with a media item's own `image` joined to its body, once.

    `article` items come back untouched, and so does a material that carries no media item at
    all: a caller that never had a video keeps the object it passed.
    """
    items = material.get("items") or ()
    if not any(str(row.get("kind") or "") in MEDIA_KINDS for row in items):
        return material
    grown: list[Mapping[str, Any]] = []
    for row in items:
        body = list(row.get("body") or ())
        art = row.get("image")
        url = str((art or {}).get("url") or "")
        if (
            str(row.get("kind") or "") in MEDIA_KINDS
            and url
            and not any(block.get("kind") == "image" and block.get("url") == url for block in body)
        ):
            body = [*body, {"kind": "image", "url": url, "alt": str(row.get("title") or "")}]
        grown.append({**row, "body": body})
    return {**material, "items": grown}
