"""Shared address and ownership helpers for the private-corpus picture tests."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_facts import PictureCapacity, of

PAPER_ART = "data:image/svg+xml"


def _item_pictures(item: ItemFacts) -> list[Picture]:
    return [
        picture
        for picture in (
            item.picture,
            *(block.picture for block in item.body if block.kind == "image"),
        )
        if picture is not None
    ]


def by_address(pool: Iterable[ItemFacts]) -> dict[str, Picture]:
    out: dict[str, Picture] = {}
    for item in pool:
        for picture in _item_pictures(item):
            if picture.url:
                out[picture.url] = picture
            for rendition in of(picture).renditions:
                out[rendition.url] = picture
    return out


def addresses(pool: Iterable[ItemFacts]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for item in pool:
        urls: set[str] = set()
        for picture in _item_pictures(item):
            if picture.url:
                urls.add(picture.url)
            urls.update(one.url for one in of(picture).renditions)
        out[item.item_id] = urls
    return out


def unsized(picture: Picture) -> Picture:
    return picture.model_copy(
        update={"facts": picture.facts.model_copy(update={"capacity": PictureCapacity()})}
    )


def strip_lead_shape(item: ItemFacts) -> ItemFacts:
    updates: dict[str, Any] = {}
    if item.picture is not None:
        updates["picture"] = unsized(item.picture)
    body = [
        block.model_copy(update={"picture": unsized(block.picture)})
        if block.kind == "image" and block.picture is not None
        else block
        for block in item.body
    ]
    return item.model_copy(update={**updates, "body": body})


def pictures_from_plans(
    plans: Sequence[tuple[str, Any, Sequence[ItemFacts]]],
) -> dict[str, Picture]:
    out: dict[str, Picture] = {}
    for _name, _plan, pool in plans:
        out.update(by_address(pool))
    return out
