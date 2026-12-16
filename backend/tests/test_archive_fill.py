"""A block's spare slots, filled from items older than the window (ADR-0059).

The settings surface has offered "Also use the archive" since the layout editor
landed, and printed a rule beside it: an item older than the section's look-back
that has never printed fills the block's spare slots. No composer code read the
flag. These tests state the rule, then hold the composer to it.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from app.composition.arrange import Block, BlockSpec
from app.composition.items import block_item
from app.composition.pipeline import SectionSpec
from app.core.item_ref import ItemRef
from app.repositories.editions import PoolCandidate, Source
from app.services.archive import fill

NOW = datetime(2026, 11, 8, 12, tzinfo=UTC)
DAY = timedelta(days=1)

SECTION: dict[str, object] = {"key": "news", "title": "News", "window": "24h"}


def _source(*, source_id: uuid.UUID | None = None, alias: str = "alpha") -> Source:
    return Source(
        source_id=source_id or uuid.uuid4(),
        name=alias.title(),
        alias=alias,
        priority=0,
        tags=(),
    )


def _age(days: float) -> datetime:
    return NOW - DAY * days


def _candidate(
    *,
    source: Source,
    age_days: float,
    canonical_url: str | None = None,
    item_id: uuid.UUID | None = None,
) -> PoolCandidate:
    """One article, published `age_days` ago, with a clock the window reads."""
    published = _age(age_days)
    item = item_id or uuid.uuid4()
    return PoolCandidate(
        ref=ItemRef(
            item_id=item,
            item_version_id=uuid.uuid4(),
            canonical_url=canonical_url,
            published_at=published,
            first_seen_at=published,
            source_alias=source.alias,
            kind="article",
            event_at=None,
        ),
        source_id=source.source_id,
        item_type="article",
        title=f"Story {published.date().isoformat()}",
        url=canonical_url,
        payload={"summary": "A story.", "text": "text " * 40},
    )


def _spec(key: str, *, max_items: int | None = 3, archive: bool = False) -> BlockSpec:
    return BlockSpec(key=key, max_items=max_items, allow_archive=archive)


def _block(spec: BlockSpec, cands: list[PoolCandidate], source: Source) -> Block:
    return Block(
        key=spec.key,
        items=tuple(block_item(cand, {source.source_id: source.name}) for cand in cands),
    )


def _fill(
    *,
    blocks: list[Block],
    specs: list[BlockSpec],
    cands: list[PoolCandidate],
    source: Source,
    seen: frozenset[uuid.UUID] = frozenset(),
    seen_urls: frozenset[str] = frozenset(),
    claimed: dict[uuid.UUID, str] | None = None,
    cap: int | None = None,
    selected: int = 0,
    repeat: bool = False,
    window: str = "24h",
    now: datetime = NOW,
):
    return fill(
        spec=SectionSpec(key="news", window=window, repeat=repeat, cap=cap),
        section=SECTION,
        blocks=blocks,
        specs=specs,
        candidates=[cand.ref for cand in cands],
        cand_by_version={cand.ref.item_version_id: cand for cand in cands},
        sources=[source],
        seen=seen,
        seen_urls=seen_urls,
        claimed=claimed or {},
        selected=selected,
        now=now,
    )


def test_a_short_block_takes_older_unseen_items_up_to_its_max() -> None:
    source = _source()
    fresh = _candidate(source=source, age_days=0.1)
    old = [_candidate(source=source, age_days=9 + index) for index in range(5)]
    spec = _spec("rail", max_items=3, archive=True)
    block = _block(spec, [fresh], source)

    result = _fill(blocks=[block], specs=[spec], cands=[fresh, *old], source=source)

    filled = result.blocks[0]
    assert len(filled.items) == 3
    # The in-window story keeps its place at the front; the archive fills behind.
    assert filled.items[0].item_version_id == fresh.ref.item_version_id
    assert {ref.item_version_id for ref in result.refs} == {
        item.ref.item_version_id for item in old[:2]
    }


def test_a_block_without_the_flag_is_left_short() -> None:
    source = _source()
    fresh = _candidate(source=source, age_days=0.1)
    old = _candidate(source=source, age_days=9)
    spec = _spec("rail", max_items=3, archive=False)
    block = _block(spec, [fresh], source)

    result = _fill(blocks=[block], specs=[spec], cands=[fresh, old], source=source)

    assert len(result.blocks[0].items) == 1
    assert result.refs == ()


def test_the_fill_only_takes_items_outside_the_window() -> None:
    """An item inside the window is the ordinary pass's business, not the fill's."""
    source = _source()
    inside = _candidate(source=source, age_days=0.5)
    spec = _spec("rail", max_items=3, archive=True)

    result = _fill(blocks=[_block(spec, [], source)], specs=[spec], cands=[inside], source=source)

    assert result.refs == ()


def test_an_item_that_already_printed_is_never_filled() -> None:
    source = _source()
    seen = _candidate(source=source, age_days=9)
    unseen = _candidate(source=source, age_days=8)
    spec = _spec("rail", max_items=3, archive=True)

    result = _fill(
        blocks=[_block(spec, [], source)],
        specs=[spec],
        cands=[seen, unseen],
        source=source,
        seen=frozenset({seen.ref.item_id}),
    )

    assert [ref.item_id for ref in result.refs] == [unseen.ref.item_id]


def test_a_canonical_url_that_already_printed_is_never_filled() -> None:
    source = _source()
    seen = _candidate(source=source, age_days=9, canonical_url="https://example.com/one")
    spec = _spec("rail", max_items=3, archive=True)

    result = _fill(
        blocks=[_block(spec, [], source)],
        specs=[spec],
        cands=[seen],
        source=source,
        seen_urls=frozenset({"https://example.com/one"}),
    )

    assert result.refs == ()


def test_an_item_another_section_claimed_is_never_filled() -> None:
    source = _source()
    claimed = _candidate(source=source, age_days=9)
    spec = _spec("rail", max_items=3, archive=True)

    result = _fill(
        blocks=[_block(spec, [], source)],
        specs=[spec],
        cands=[claimed],
        source=source,
        claimed={claimed.ref.item_id: "lead"},
    )

    assert result.refs == ()


def test_one_item_fills_one_block() -> None:
    """Two flagged blocks never print the same archive item twice."""
    source = _source()
    old = _candidate(source=source, age_days=9)
    specs = [_spec("first", max_items=3, archive=True), _spec("second", max_items=3, archive=True)]
    blocks = [_block(spec, [], source) for spec in specs]

    result = _fill(blocks=blocks, specs=specs, cands=[old], source=source)

    assert len(result.refs) == 1
    printed = [item for block in result.blocks for item in block.items]
    assert [item.item_version_id for item in printed] == [old.ref.item_version_id]


def test_the_fill_never_exceeds_the_sections_cap() -> None:
    source = _source()
    olds = [_candidate(source=source, age_days=9 + index) for index in range(4)]
    spec = _spec("rail", max_items=4, archive=True)

    result = _fill(
        blocks=[_block(spec, [], source)],
        specs=[spec],
        cands=olds,
        source=source,
        cap=2,
    )

    assert len(result.refs) == 2


def test_a_repeat_section_never_fills_from_the_archive() -> None:
    """A repeat section reprints by design, so "never printed" has no meaning."""
    source = _source()
    old = _candidate(source=source, age_days=9)
    spec = _spec("rail", max_items=3, archive=True)
    result = _fill(
        blocks=[_block(spec, [], source)],
        specs=[spec],
        cands=[old],
        source=source,
        repeat=True,
    )

    assert result.refs == ()


def test_a_contents_block_never_fills_from_the_archive() -> None:
    """A pointer names a story another section prints; it holds no archive."""
    source = _source()
    old = _candidate(source=source, age_days=9)
    spec = BlockSpec(key="index", max_items=3, look="contents", allow_archive=True)

    result = _fill(blocks=[_block(spec, [], source)], specs=[spec], cands=[old], source=source)

    assert result.refs == ()


def test_a_block_with_no_max_takes_one_archive_item() -> None:
    """The surface promises "1 more item" when no maximum is set (summary.ts)."""
    source = _source()
    olds = [_candidate(source=source, age_days=9 + index) for index in range(3)]
    spec = _spec("rail", max_items=None, archive=True)

    result = _fill(blocks=[_block(spec, [], source)], specs=[spec], cands=olds, source=source)

    assert len(result.refs) == 1


def test_the_fill_respects_the_blocks_own_selection() -> None:
    """A block that names one source cannot be filled from another's archive."""
    ours = _source(alias="alpha")
    theirs = _source(alias="beta")
    keep = _candidate(source=ours, age_days=9)
    other = _candidate(source=theirs, age_days=8)
    spec = BlockSpec(
        key="rail",
        max_items=3,
        allow_archive=True,
        selection={"aliases": ["alpha"]},
    )

    result = _fill(blocks=[_block(spec, [], ours)], specs=[spec], cands=[keep, other], source=ours)

    assert [ref.item_id for ref in result.refs] == [keep.ref.item_id]


def test_a_full_block_is_not_filled() -> None:
    source = _source()
    fresh = _candidate(source=source, age_days=0.1)
    old = _candidate(source=source, age_days=9)
    spec = _spec("rail", max_items=1, archive=True)

    result = _fill(
        blocks=[_block(spec, [fresh], source)],
        specs=[spec],
        cands=[fresh, old],
        source=source,
    )

    assert result.refs == ()
