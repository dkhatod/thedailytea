"""A block's spare slots, filled from items older than the look-back (ADR-0059).

The settings surface calls this "Also use the archive", and states the rule it
buys: *an item older than the look-back that has never printed can fill the slots
a block did not use.* The ordinary selection pass cannot do that, because it cuts
everything outside the window (step 2) before it knows which block came out
short. So this pass runs after the blocks are assigned, and only ever appends: an
archive item lands behind the items the window gave the block, and never
displaces one.

Three facts keep it bounded and honest:

- It runs per block, not per section, because the flag is the block's. A section
  with one flagged rail and one unflagged rail fills the rail only.
- It is bounded three ways — the block's `max`, the section's `cap`, and the
  edition ceiling its caller adds — so a short section cannot grow a page.
- It never takes an item the paper printed, one another section claimed, or one
  inside the window. Those are the ordinary pass's decisions, and this pass may
  not revisit them.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from app.composition.arrange import Block, BlockSpec
from app.composition.feed import feed_of, matches
from app.composition.items import block_item
from app.composition.layout import BlockItem
from app.composition.pipeline import SectionSpec, window_delta
from app.core.item_ref import ItemRef
from app.repositories.editions import PoolCandidate, Source

# What a block takes from the archive when it names no `max`. The surface says
# "1 more item" for that case (`summary.ts`), so the composer and the sentence
# agree, and a hand-written layout cannot turn one flag into a whole page.
DEFAULT_FILL = 1


@dataclass(frozen=True, slots=True)
class ArchiveFill:
    """The blocks, with their spare slots filled, and what the fill took."""

    blocks: tuple[Block, ...]
    refs: tuple[ItemRef, ...]

    @property
    def versions(self) -> frozenset[uuid.UUID]:
        return frozenset(ref.item_version_id for ref in self.refs)

    @property
    def item_ids(self) -> frozenset[uuid.UUID]:
        return frozenset(ref.item_id for ref in self.refs)


def fill(
    *,
    spec: SectionSpec,
    section: Mapping[str, object],
    blocks: Sequence[Block],
    specs: Sequence[BlockSpec],
    candidates: Sequence[ItemRef],
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    sources: list[Source],
    seen: frozenset[uuid.UUID],
    seen_urls: frozenset[str],
    claimed: Mapping[uuid.UUID, str],
    selected: int,
    now: datetime,
) -> ArchiveFill:
    """Fill each flagged block's spare slots from the archive.

    `candidates` is the section's ranked pool, so an archive item is chosen by
    the same ranker as the rest and the newest of the old stories comes first.
    An item is skipped when the paper has shown it (`seen`, `seen_urls`), when
    another section holds it (`claimed`), when the section's `cap` is spent, and
    when the block's own selection does not accept it.

    `selected` is how many items the section already took, so the cap counts
    both passes.
    """
    by_key = {block_spec.key: block_spec for block_spec in specs}
    # A repeat section reprints by design, so "has never printed" says nothing
    # about what it should print. The flag is inert there (ADR-0059 §3).
    if spec.repeat:
        return ArchiveFill(blocks=tuple(blocks), refs=())

    source_name = {source.source_id: source.name for source in sources}
    printed = {item.item_version_id for block in blocks for item in block.items}
    # The fill decides what already printed from the candidate, because a block
    # item carries no item id and no canonical URL. A hole in the map would let a
    # duplicate through, so it is an error, not a skip.
    missing = printed - cand_by_version.keys()
    if missing:
        raise ValueError(f"archive fill: {len(missing)} printed versions are not candidates")
    printed_ids = {cand_by_version[version].ref.item_id for version in printed}
    urls = {
        url
        for url in (cand_by_version[version].ref.canonical_url for version in printed)
        if url is not None
    }
    seen_versions = set(printed)
    seen_items = set(printed_ids)
    cutoff = now - window_delta(spec.window)
    budget = None if spec.cap is None else spec.cap - selected
    filled = list(blocks)
    refs: list[ItemRef] = []

    for at, block in enumerate(filled):
        block_spec = by_key.get(block.key)
        # A contents block names stories other sections print, so it holds no
        # selection of its own to fill from (ADR-0045).
        if block_spec is None or not block_spec.allow_archive or block_spec.look == "contents":
            continue
        limit = block_spec.max_items if block_spec.max_items is not None else DEFAULT_FILL
        room = limit - len(block.items)
        if room <= 0:
            continue
        selection = (
            block_spec.selection if not feed_of(block_spec.selection).all_sources else section
        )
        extra: list[BlockItem] = []
        for ref in candidates:
            if len(extra) >= room or (budget is not None and len(refs) >= budget):
                break
            if ref.item_version_id in seen_versions or ref.item_id in seen_items:
                continue
            if ref.clock >= cutoff:
                # Inside the window: the ordinary pass owns this item.
                continue
            if ref.item_id in claimed or ref.item_id in seen:
                continue
            if ref.canonical_url is not None and (
                ref.canonical_url in seen_urls or ref.canonical_url in urls
            ):
                continue
            cand = cand_by_version[ref.item_version_id]
            if not matches([cand], selection, sources):
                continue
            extra.append(block_item(cand, source_name))
            refs.append(ref)
            seen_versions.add(ref.item_version_id)
            seen_items.add(ref.item_id)
            if ref.canonical_url is not None:
                urls.add(ref.canonical_url)
        if extra:
            filled[at] = replace(block, items=block.items + tuple(extra))

    return ArchiveFill(blocks=tuple(filled), refs=tuple(refs))
