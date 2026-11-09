"""What a corpus must hold before it can test the composer.

A catalogue that has only ever met short stories will pass every test about short
stories. This is the census: how much of each kind a corpus carries, how long its
longest item is, and how much of the material is pictures. The thresholds below
are the "teeth" — a corpus that misses one cannot claim to exercise the kind
table, and a test says so rather than a reviewer noticing.

Nothing here composes. It reads a `Scenario` and counts.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..model import Scenario

MIN_ITEMS_PER_KIND = 3
"""A kind seen once is an anecdote. Three makes it a case."""

MIN_PICTURES_IN_A_PHOTO_ITEM = 3
"""At least one article or picture story must carry three pictures, so a band and a
photo spread have material to print."""

PHOTO_KINDS = ("article", "picture-story")
"""Kinds that carry a *set* of pictures. A video or an episode carries one poster,
and a data report carries a figure, not a photograph."""

POSTER_KINDS = ("video", "audio")
"""Kinds that carry one picture: the poster on the tile."""

LONG_READ_BLOCKS = 24
"""One item this long or longer, so continuation pages are exercised."""

SHORT_ITEM_BLOCKS = 4
"""One item this short or shorter, so a page has something that fits a small hole."""

MIN_PICTURE_SHARE = 0.15
"""Pictures as a share of all blocks, so the sheet has pictures to argue about."""


@dataclass(frozen=True, slots=True)
class KindCount:
    """How much of one kind a corpus carries."""

    items: int = 0
    blocks: int = 0
    pictures: int = 0
    most_pictures_in_one_item: int = 0

    def as_json(self) -> dict[str, int]:
        return {
            "items": self.items,
            "blocks": self.blocks,
            "pictures": self.pictures,
            "most_pictures_in_one_item": self.most_pictures_in_one_item,
        }


@dataclass(frozen=True, slots=True)
class Census:
    """A corpus counted, so a claim about its breadth can be checked."""

    kinds: dict[str, KindCount] = field(default_factory=dict)
    items: int = 0
    blocks: int = 0
    pictures: int = 0
    longest: int = 0
    shortest: int = 0

    @property
    def picture_share(self) -> float:
        return self.pictures / self.blocks if self.blocks else 0.0

    def teeth(self) -> list[str]:
        """Every threshold this corpus misses, in the words of the rule."""
        problems: list[str] = []
        for kind, count in sorted(self.kinds.items()):
            if count.items < MIN_ITEMS_PER_KIND:
                problems.append(f"{kind}: {count.items} items, need {MIN_ITEMS_PER_KIND}")
        for kind in PHOTO_KINDS:
            count = self.kinds.get(kind)
            if count is None:
                problems.append(f"{kind}: no items at all")
            elif count.most_pictures_in_one_item < MIN_PICTURES_IN_A_PHOTO_ITEM:
                problems.append(
                    f"{kind}: at most {count.most_pictures_in_one_item} pictures in one "
                    f"item, need {MIN_PICTURES_IN_A_PHOTO_ITEM}"
                )
        for kind in POSTER_KINDS:
            count = self.kinds.get(kind)
            if count is None:
                problems.append(f"{kind}: no items at all")
            elif count.most_pictures_in_one_item < 1:
                problems.append(f"{kind}: no poster picture on any item")
        if self.longest < LONG_READ_BLOCKS:
            problems.append(f"longest item is {self.longest} blocks, need {LONG_READ_BLOCKS}")
        if self.shortest > SHORT_ITEM_BLOCKS:
            problems.append(
                f"shortest item is {self.shortest} blocks, need {SHORT_ITEM_BLOCKS} or fewer"
            )
        if self.picture_share < MIN_PICTURE_SHARE:
            problems.append(
                f"pictures are {self.picture_share:.0%} of blocks, need {MIN_PICTURE_SHARE:.0%}"
            )
        return problems

    def as_json(self) -> dict[str, object]:
        return {
            "kinds": {kind: count.as_json() for kind, count in sorted(self.kinds.items())},
            "items": self.items,
            "blocks": self.blocks,
            "pictures": self.pictures,
            "picture_share": round(self.picture_share, 4),
            "longest": self.longest,
            "shortest": self.shortest,
            "teeth": self.teeth(),
        }


def census(scenario: Scenario) -> Census:
    """Count one corpus by kind, length and pictures."""
    kinds: dict[str, KindCount] = {}
    items = blocks = pictures = 0
    longest = shortest = 0
    for index, item_id in enumerate(scenario.all_item_ids()):
        item = scenario.item(item_id)
        count = kinds.get(item.kind, KindCount())
        in_item = sum(1 for block in item.body if block.get("kind") == "image")
        kinds[item.kind] = KindCount(
            items=count.items + 1,
            blocks=count.blocks + len(item.body),
            pictures=count.pictures + in_item,
            most_pictures_in_one_item=max(count.most_pictures_in_one_item, in_item),
        )
        items += 1
        blocks += len(item.body)
        pictures += in_item
        longest = max(longest, len(item.body))
        shortest = len(item.body) if index == 0 else min(shortest, len(item.body))
    return Census(
        kinds=kinds,
        items=items,
        blocks=blocks,
        pictures=pictures,
        longest=longest,
        shortest=shortest,
    )


__all__ = [
    "LONG_READ_BLOCKS",
    "MIN_ITEMS_PER_KIND",
    "MIN_PICTURES_IN_A_PHOTO_ITEM",
    "MIN_PICTURE_SHARE",
    "PHOTO_KINDS",
    "POSTER_KINDS",
    "SHORT_ITEM_BLOCKS",
    "Census",
    "KindCount",
    "census",
]
