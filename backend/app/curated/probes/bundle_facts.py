"""The measured facts a bundle states about the pictures the edition prints.

A bundle's `items` is a display projection: a name, and not the text of it. The art judge
(`app.curated.critic.art`) needs the opposite — the pixels a picture measured to: its cells,
its quiet region, its subject's mask and box, its frame, the text baked into it. Those facts
are in hand when a bundle is written (`probes.review.bundle_of` is given the pool the plan places
in itself), so the bundle states them rather than leaving every reader to re-measure the
corpus or to guess.

Two rules keep this honest:

1. **The bundle carries the picture, not the item.** `Picture` is the measured record; an
   item's body is the source's text and no bundle duplicates it.
2. **A reader never invents a fact.** `facts_of` hands the judge an envelope whose one
   populated field is `picture` — which is the only field the art law reads
   (`critic.art.art_finding.picture_record`). The absent fields are absent, not guessed.

A picture with no measurements is carried too (`capacity` and `palette` state nothing measured):
the judge must be able to say `unmeasured` about a page it can see is unmeasured, rather than
about a page it cannot see at all.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.curated.contracts.blocks import Picture
from app.curated.contracts.facts import ItemFacts


def item_view(item: ItemFacts) -> dict[str, Any]:
    """What the station prints above a primitive's item: a name, not the text of it."""
    return {
        "title": item.title,
        "creator": item.creator.name,
        "kind": item.kind,
        "outlet": item.outlet,
        "minutes": item.length.value if item.length is not None else None,
        "unit": item.length.unit if item.length is not None else None,
        "has_body": bool(item.body),
    }


def printed(facts: Mapping[str, ItemFacts], item_ids: Iterable[str]) -> dict[str, Any]:
    """The picture record of every placed item that has one, by item id, as bundle JSON.

    `item_ids` is the edition's own account of what it places (`probes.review._placed`): a bundle
    states the facts of the pictures it may print, not the 672 a day's pool holds.
    """
    out: dict[str, Any] = {}
    for item_id in dict.fromkeys(item_ids):
        item = facts.get(item_id)
        if item is not None and item.picture is not None:
            out[item_id] = item.picture.model_dump(mode="json")
    return out


def facts_of(bundle: Mapping[str, Any]) -> dict[str, ItemFacts]:
    """A stored bundle's picture facts, as the mapping the art judge reads.

    Built with `model_construct`: the bundle states one field of an item's facts (its picture),
    and the art rules read that field alone. A bundle with no pictures states that plainly and
    reads as an empty mapping, so a page composed before measurement is unmeasured, not passed.
    """
    return {
        str(item_id): ItemFacts.model_construct(picture=Picture.model_validate(record))
        for item_id, record in (bundle.get("pictures") or {}).items()
    }


__all__ = ["facts_of", "item_view", "printed"]
