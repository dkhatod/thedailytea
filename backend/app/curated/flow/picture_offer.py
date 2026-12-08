"""Every picture an item has, offered once (GAP-53, TASK-DK0556 C1).

An item states its pictures in two places: its body's image blocks and its own top-level
`picture` (a video's thumbnail lives only there). A consumer that read the body alone never saw
the second kind, so 90 thumbnails in a 262-item pool were never offered. This is the one read:
beats, rooms and walls ask it, and the gate that refuses a picture is the consumer's own (a
room wants a sharp ground, a beat wants a quiet one), stated by structured reasons.

Offering is not placing: an offer carries the measured facts and says where the picture came
from; it refuses nothing.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_facts import PictureFacts, of


@dataclass(frozen=True)
class PictureOffer:
    """One picture an item can show, where it came from and what was measured of it."""

    item_id: str
    picture: Picture
    source: Literal["top", "body"]
    #: The body block it came from; `None` for the item's own picture.
    block_index: int | None = None

    @property
    def url(self) -> str:
        return self.picture.url or ""

    @property
    def facts(self) -> PictureFacts:
        return of(self.picture)


def pictures_of(item: ItemFacts) -> list[PictureOffer]:
    """The item's own picture first, then its body stills, one offer per address."""
    offers: list[PictureOffer] = []
    seen: set[str] = set()
    if item.picture is not None and item.picture.url:
        seen.add(item.picture.url)
        offers.append(PictureOffer(item.item_id, item.picture, "top"))
    for index, block in enumerate(item.body):
        picture = block.picture if block.kind == "image" else None
        if picture is None or not picture.url or picture.url in seen:
            continue
        seen.add(picture.url)
        offers.append(PictureOffer(item.item_id, picture, "body", index))
    return offers


def pictures_of_all(items: Iterable[ItemFacts]) -> list[PictureOffer]:
    """Every offer of every item, in the items' own order."""
    return [offer for item in items for offer in pictures_of(item)]
