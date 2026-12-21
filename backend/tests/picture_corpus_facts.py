"""Shared address and ownership helpers for the private-corpus picture tests."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_facts import PictureCapacity, of
from app.curated.contracts.renditions import forms_for, identity, provable
from app.curated.flow.picture_width import aspect_of
from app.curated.styles import Style

PAPER_ART = "data:image/svg+xml"


def _item_pictures(item: ItemFacts) -> list[Picture]:
    pictures = [
        item.picture,
        *(block.picture for block in item.body if block.kind == "image"),
        *(entry.picture for entry in item.entries),
        *(entry.banner for entry in item.entries),
    ]
    return [picture for picture in pictures if picture is not None]


def _addresses_of(picture: Picture) -> set[str]:
    urls = {picture.url} if picture.url else set()
    urls.update(one.url for one in of(picture).renditions)
    if picture.url:
        urls.update(one.url for one in forms_for(picture.url))
    return urls


def by_address(pool: Iterable[ItemFacts]) -> dict[str, Picture]:
    out: dict[str, Picture] = {}
    for item in pool:
        for picture in _item_pictures(item):
            for url in _addresses_of(picture):
                out[url] = picture
                out[identity(url)] = picture
    return out


def find_picture(pictures: dict[str, Picture], src: str) -> Picture | None:
    return pictures.get(src) or pictures.get(identity(src))


def _item_urls(item: ItemFacts) -> set[str]:
    urls: set[str] = set()
    pictures = [
        item.picture,
        *(block.picture for block in item.body if block.kind == "image"),
    ]
    for picture in pictures:
        if picture is not None:
            urls |= _addresses_of(picture)
    return urls


def _entry_urls(entry: Any) -> set[str]:
    urls: set[str] = set()
    if entry.picture is not None:
        urls |= _addresses_of(entry.picture)
    if entry.banner is not None:
        urls |= _addresses_of(entry.banner)
    return urls


def addresses(pool: Iterable[ItemFacts]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for item in pool:
        out[item.item_id] = _item_urls(item)
        for entry in item.entries:
            out[entry.entry_id] = _entry_urls(entry)
    return out


def owned(stated: Iterable[str], src: str) -> bool:
    return any(provable(one, src) for one in stated)


def bundle_pools(
    bundles: Mapping[str, dict], plans: Sequence[tuple[str, Any, Sequence[ItemFacts]]]
) -> dict[str, Sequence[ItemFacts]]:
    candidates: dict[str, list[Sequence[ItemFacts]]] = {}
    for name, _plan, pool in plans:
        candidates.setdefault(name, []).append(pool)
    out: dict[str, Sequence[ItemFacts]] = {}
    for name, bundle in bundles.items():
        wanted = set(bundle["items"])
        match = next(
            (
                pool
                for pool in candidates.get(name, ())
                if wanted <= {item.item_id for item in pool}
            ),
            None,
        )
        assert match is not None, f"no corpus pool composes the bundle {name}"
        out[name] = match
    return out


def shape_ratio(style: Style, picture: Picture) -> float:
    shape = of(picture).capacity.shape
    if shape is not None and shape.aspect:
        return shape.aspect
    across, down = (int(side) for side in aspect_of(style, picture).split(":"))
    return across / down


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


def bundle_pictures(bundle: dict) -> list[dict]:
    return [
        primitive
        for frame in bundle["frames"]
        if frame["plan"] is not None
        for page in frame["plan"]["pages"]
        for primitive in page["primitives"]
        if primitive["type"] == "picture"
    ]


def pictures_by_day(
    plans: Sequence[tuple[str, Any, Sequence[ItemFacts]]],
) -> dict[str, dict[str, Picture]]:
    out: dict[str, dict[str, Picture]] = {}
    for name, _plan, pool in plans:
        day = out.setdefault(name, {})
        for url, picture in by_address(pool).items():
            day.setdefault(url, picture)
    return out
