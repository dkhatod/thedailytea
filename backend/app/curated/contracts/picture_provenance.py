"""Which picture a plan draws is a source photograph or trusted generated paper art.

The two draw differently and own differently. A source photograph proves its exact asset
address against the item whose picture it is; generated paper art is ground furniture, owns
no item, and states the words a reader can hear in its place.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal

from .picture_facts import of
from .renditions import forms_for, provable

if TYPE_CHECKING:
    from .blocks import Picture

PictureClass = Literal["generated", "source", "other"]

GENERATED_ART_PREFIX = "data:image/svg+xml;charset=utf-8,"


def _scheme(src: str) -> str:
    scheme, sep, _ = src.strip().partition(":")
    return scheme.casefold() if sep else ""


def picture_class(primitive: object) -> PictureClass:
    """Which kind of picture primitive this is: generated art, source photograph or other."""
    if getattr(primitive, "type", None) != "picture":
        return "other"
    src = getattr(primitive, "src", None)
    if isinstance(src, str):
        if src.startswith(GENERATED_ART_PREFIX):
            return "generated"
        if _scheme(src) in ("http", "https"):
            return "source"
    return "other"


def generated_art_problem(primitive: object) -> str | None:
    """Why a data or generated picture primitive breaks the generated-art contract, or None."""
    if getattr(primitive, "type", None) != "picture":
        return None
    src = getattr(primitive, "src", None)
    if not isinstance(src, str) or _scheme(src) != "data":
        return None
    if not src.startswith(GENERATED_ART_PREFIX):
        return "a data picture draws trusted generated SVG art, never another data address"
    if getattr(primitive, "role", None) != "ground":
        return "generated paper art is ground furniture"
    for name in ("item_id", "picture_item_id", "open_item_id"):
        if getattr(primitive, name, None) is not None:
            return f"generated paper art owns no {name}"
    if not str(getattr(primitive, "alt", None) or "").strip():
        return "generated paper art states its accessible description"
    if getattr(primitive, "clip", None) is not None:
        return "generated paper art is not clipped as a photograph"
    if getattr(primitive, "filter", None) is not None:
        return "generated paper art is not treated as a photograph"
    return None


def _addresses_of(picture: Picture) -> set[str]:
    urls = {picture.url} if picture.url else set()
    urls.update(one.url for one in of(picture).renditions)
    if picture.url:
        urls.update(one.url for one in forms_for(picture.url))
    return urls


def owner_pictures(owner_id: str, facts: Mapping[str, Any]) -> tuple[Picture, ...]:
    """Every measured picture the stated owner can prove: an item's or an entry's own."""
    found: list[Picture] = []
    for item in facts.values():
        if item.item_id == owner_id:
            if item.picture is not None:
                found.append(item.picture)
            found.extend(
                block.picture
                for block in item.body
                if getattr(block, "kind", None) == "image" and block.picture is not None
            )
        for entry in getattr(item, "entries", ()):
            if entry.entry_id == owner_id:
                if entry.picture is not None:
                    found.append(entry.picture)
                if entry.banner is not None:
                    found.append(entry.banner)
    return tuple(found)


def proves_source(src: str | None, owner_id: str | None, facts: Mapping[str, Any]) -> bool:
    """Whether the stated owner's facts prove the exact asset address a picture draws."""
    if not src or not owner_id:
        return False
    return any(
        provable(stated, src)
        for picture in owner_pictures(owner_id, facts)
        for stated in _addresses_of(picture)
    )


__all__ = [
    "GENERATED_ART_PREFIX",
    "PictureClass",
    "generated_art_problem",
    "owner_pictures",
    "picture_class",
    "proves_source",
]
