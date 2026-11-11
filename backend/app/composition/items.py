"""What a block holds: one read candidate, measured once for every look.

`PoolCandidate` is a *read* row — a title, a payload, a source id. A block holds
a `BlockItem`: text, pictures, facets, a source name, all resolved before any
look draws it. This module is the one place that conversion happens, so a story
looks the same whether a section selected it or a hand-back offered it.

`Candidate` is a protocol rather than an import of the repository class: the
composition layer says what it needs from a row, and the read DTO happens to
provide it. That keeps the arrows pointing one way (`services` -> `composition`).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Protocol

from app.composition.facets import facets_of
from app.composition.layout import BlockItem, item_blocks, item_text
from app.composition.paywall import printable
from app.composition.pipeline import ItemRef

#: A placement that has not been made yet: (item version, block key) and, in the
#: value, the item, the key of the section that owns the row, and the reasons the
#: row will carry. Selection and a recovered item both write here, and the
#: edition's rows are read out of it after the solve.
Pending = dict[tuple[uuid.UUID, str], tuple[ItemRef, str, tuple[dict[str, object], ...]]]


class Candidate(Protocol):
    """The minimum a read row must offer to become what a block holds.

    Read-only properties, not attributes: the read DTO is a frozen row, and a
    protocol that asked it to be writable would exclude the very type this module
    exists to convert.
    """

    @property
    def ref(self) -> ItemRef: ...

    @property
    def title(self) -> str | None: ...

    @property
    def payload(self) -> dict[str, object]: ...

    @property
    def item_type(self) -> str: ...

    @property
    def source_id(self) -> uuid.UUID: ...


def text_or_none(value: object) -> str | None:
    """A stored text field, or None when it is absent or blank."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def image_url(value: object) -> str | None:
    """The item's own picture, when the extractor stored one."""
    if not isinstance(value, Mapping):
        return None
    return text_or_none(value.get("url"))


def block_item(cand: Candidate, source_name: Mapping[uuid.UUID, str]) -> BlockItem:
    """One item as a block holds it, measured once for every look.

    A body the paper cannot prove is the whole post is not measured
    (`app.composition.paywall`, docs/adr/0070). The pool already refuses such an
    item, so this is the second gate: a caller that builds a block some other way
    (a hand-back, a sketch, a test) cannot give half a story a full page of room.
    """
    whole = printable(cand.payload)
    body = cand.payload if whole else {}
    return BlockItem(
        item_version_id=cand.ref.item_version_id,
        text=item_text(cand.title, body),
        blocks=item_blocks(body),
        title=cand.title,
        summary=text_or_none(cand.payload.get("summary")) if whole else None,
        byline=text_or_none(cand.payload.get("author")),
        image_url=image_url(cand.payload.get("image")),
        item_type=cand.item_type,
        # The typed view a look draws, built once here and frozen on the
        # placement by the walk.
        facets=facets_of(
            cand.item_type,
            cand.title,
            cand.payload,
            published_at=cand.ref.published_at,
        ),
        # The brief's source line prints this name, on the row the composer
        # charges for it (docs/page-contract.md §4).
        source=source_name.get(cand.source_id) or None,
    )
