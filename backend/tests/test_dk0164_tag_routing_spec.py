"""Executable spec for the agreed tag-routing semantics.

Guards cover the agreed semantics. The shape is additive: a flat `feed.tags` list
stays OR, and a new `feed.groups` list holds groups whose terms must all match.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.composition.feed import matches
from app.composition.pipeline import ItemRef
from app.repositories.editions import PoolCandidate, Source

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


def _source(alias: str, *, tags: tuple[str, ...] = ()) -> Source:
    return Source(
        source_id=uuid.uuid4(), name=alias.capitalize(), alias=alias, priority=3, tags=tags
    )


def _cand(alias: str, kind: str = "article") -> PoolCandidate:
    return PoolCandidate(
        ref=ItemRef(
            item_id=uuid.uuid4(),
            item_version_id=uuid.uuid4(),
            canonical_url=f"https://example.test/{uuid.uuid4().hex}",
            published_at=NOW,
            first_seen_at=NOW,
            source_alias=alias,
            kind=kind,
        ),
        source_id=uuid.uuid4(),
        title=f"{kind} from {alias}",
        url=None,
        payload={},
    )


def _kinds(matched: list[PoolCandidate]) -> list[str]:
    return sorted(cand.ref.kind for cand in matched)


def test_an_origin_word_selects_its_source() -> None:
    pool = [_cand("substacker")]
    sources = [_source("substacker", tags=("substack", "article"))]

    matched = matches(pool, {"feed": {"tags": ["substack"]}}, sources)

    assert _kinds(matched) == ["article"]


def test_a_flat_list_stays_or() -> None:
    pool = [_cand("substacker"), _cand("channel", kind="video")]
    sources = [
        _source("substacker", tags=("substack", "article")),
        _source("channel", tags=("video",)),
    ]

    matched = matches(pool, {"feed": {"tags": ["substack", "video"]}}, sources)

    assert _kinds(matched) == ["article", "video"]


def test_a_converted_label_keeps_selecting_its_old_set() -> None:
    pool = [_cand("mixed", kind="article"), _cand("mixed", kind="video")]
    sources = [_source("mixed", tags=("video-legacy", "article"))]

    matched = matches(pool, {"feed": {"tags": ["video-legacy"]}}, sources)

    assert _kinds(matched) == ["article", "video"]


def test_a_kind_word_selects_the_item_kind() -> None:
    pool = [_cand("channel", kind="video")]
    sources = [_source("channel", tags=("youtube", "video"))]

    matched = matches(pool, {"feed": {"tags": ["video"]}}, sources)

    assert _kinds(matched) == ["video"]


def test_a_mixed_source_splits_by_kind() -> None:
    pool = [_cand("mixed", kind="article"), _cand("mixed", kind="video")]
    sources = [_source("mixed", tags=("substack", "article", "video"))]

    matched = matches(pool, {"feed": {"tags": ["video"]}}, sources)

    assert _kinds(matched) == ["video"]


def test_a_narrowed_source_does_not_offer_a_kind_it_lacks() -> None:
    """It passes today for a source-level reason; it must still hold once a
    kind word reads the item's own kind."""
    pool = [_cand("mixed", kind="article"), _cand("mixed", kind="video")]
    sources = [_source("mixed", tags=("substack", "article"))]

    matched = matches(pool, {"feed": {"tags": ["video"]}}, sources)

    assert matched == []


def test_a_group_requires_every_term() -> None:
    pool = [_cand("mixed", kind="article"), _cand("mixed", kind="video")]
    sources = [_source("mixed", tags=("substack", "article", "video"))]

    matched = matches(pool, {"feed": {"groups": [["substack", "video"]]}}, sources)

    assert _kinds(matched) == ["video"]
