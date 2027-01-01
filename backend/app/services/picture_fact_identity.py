"""Picture facts bound into a recipe identity: every picture in ItemFacts, deterministic.

The recipe freezes one digest row per picture address (lead, body, entry). Replay fills a
missing payload fact only when the derived store record matches the frozen content digest, so
a warm cache that measured a picture later can never change a published recipe's inputs.
"""

from __future__ import annotations

import hashlib
from collections.abc import Collection, Iterator, Mapping, Sequence

from pydantic import BaseModel

from app.curated.contracts.blocks import Picture
from app.curated.contracts.canonical import json_digest
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.composition_identity import PictureFactMaterial
from app.curated.contracts.facts import ItemFacts


def _pictures(value: object) -> Iterator[Picture]:
    if isinstance(value, Picture):
        yield value
        return
    if isinstance(value, BaseModel):
        for name in type(value).model_fields:
            yield from _pictures(getattr(value, name, None))
        return
    if isinstance(value, (list, tuple)):
        for one in value:
            yield from _pictures(one)


def picture_facts_from_facts(
    facts: Mapping[str, ItemFacts], *, only: Collection[str] | None = None
) -> tuple[PictureFactMaterial, ...]:
    """One sorted digest row per picture in the item facts, optionally frozen addresses only."""
    found: list[PictureFactMaterial] = []
    for item in facts.values():
        for picture in _pictures(item):
            url = (picture.url or "").strip()
            if not url:
                continue
            address = hashlib.sha256(url.encode("utf-8")).hexdigest()
            if only is not None and address not in only:
                continue
            record = picture.facts
            found.append(
                PictureFactMaterial(
                    address_sha256=address,
                    facts_version=SCHEMA_VERSION,
                    content_digest=record.content_hash or "",
                    facts_digest=json_digest(record.model_dump(mode="json"))[0],
                )
            )
    found.sort(key=lambda one: one.address_sha256)
    return tuple(found)


def frozen_picture_facts(
    materials: Sequence[PictureFactMaterial],
) -> dict[str, str]:
    """The frozen address -> content-digest map recipe replay resolves against."""
    return {one.address_sha256: one.content_digest for one in materials}


__all__ = ["frozen_picture_facts", "picture_facts_from_facts"]
