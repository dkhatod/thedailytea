"""Section feed matching by type and tag (TASK-DK0096; design §2 finding 3).

**Written before the fix** from the probe in capture b75c22a0. The probe
proved two bugs: `feed.types` was read only at the section's top level, so the
front page preset's `feed.types: ["article"]` admitted every kind of item; and
tags were matched against the *letters* of a source's name, because the
edition `Source` snapshot carried none of its own.

The matcher is pure and static, so these tests build candidates directly and
need no database. The integration proof (the front page still fills from the
preset) is in `test_compose_service.py`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.composition.pipeline import ItemRef
from app.repositories.editions import PoolCandidate, Source
from app.services.compose import ComposeService

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


def _source(alias: str, *, tags: tuple[str, ...] = ()) -> Source:
    return Source(
        source_id=uuid.uuid4(),
        name=alias.capitalize(),
        alias=alias,
        priority=3,
        tags=tags,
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


def _aliases(matched: list[PoolCandidate]) -> list[str]:
    return [cand.ref.source_alias for cand in matched]


def test_a_stored_kind_filter_is_ignored() -> None:
    """Kinds are no longer a facet: a saved `types` key changes nothing.

    An older paper still carries it, and a section must print the same items
    before and after the key is read.
    """
    pool = [_cand("alpha"), _cand("alpha", kind="video")]
    sources = [_source("alpha")]

    matched = ComposeService._feed_match(pool, {"feed": {"types": ["article"]}}, sources)

    assert [cand.ref.kind for cand in matched] == ["article", "video"]


def test_feed_tags_match_source_tags() -> None:
    pool = [_cand("alpha"), _cand("beta")]
    sources = [_source("alpha", tags=("tech",)), _source("beta", tags=("sport",))]

    matched = ComposeService._feed_match(pool, {"feed": {"tags": ["tech"]}}, sources)

    assert _aliases(matched) == ["alpha"]


def test_one_letter_tag_does_not_match_a_name() -> None:
    """A tag is compared with a source's tags, never with its name's letters."""
    pool = [_cand("alpha")]
    untagged = [_source("alpha")]
    tagged = [_source("alpha", tags=("a",))]

    assert ComposeService._feed_match(pool, {"feed": {"tags": ["a"]}}, untagged) == []
    assert _aliases(ComposeService._feed_match(pool, {"feed": {"tags": ["a"]}}, tagged)) == [
        "alpha"
    ]


def test_empty_feed_takes_every_linked_source() -> None:
    """A brand-new reader's paper stays full: no feed names every source."""
    pool = [_cand("alpha"), _cand("beta", kind="video")]
    sources = [_source("alpha"), _source("beta")]

    assert _aliases(ComposeService._feed_match(pool, {}, sources)) == ["alpha", "beta"]
    assert _aliases(ComposeService._feed_match(pool, {"feed": {}}, sources)) == ["alpha", "beta"]


def test_a_tag_that_matches_nothing_selects_nothing() -> None:
    """An empty section is stated by its `empty` copy, not by a silent fallback."""
    pool = [_cand("alpha")]
    sources = [_source("alpha", tags=("tech",))]

    assert ComposeService._feed_match(pool, {"feed": {"tags": ["gardening"]}}, sources) == []


def test_older_top_level_shape_still_selects() -> None:
    """Layouts written before `feed` key their aliases at the top."""
    pool = [_cand("alpha"), _cand("beta"), _cand("beta", kind="video")]
    sources = [_source("alpha"), _source("beta")]

    section = {"aliases": ["beta"]}

    matched = ComposeService._feed_match(pool, section, sources)

    assert _aliases(matched) == ["beta", "beta"]


def test_a_block_selection_uses_the_same_vocabulary() -> None:
    """A block's flat `selection` is read by the same matcher as a section."""
    tech = _cand("alpha")
    sport = _cand("beta")
    sources = [_source("alpha", tags=("tech",)), _source("beta", tags=("sport",))]

    assert ComposeService._selection_accepts({"tags": ["tech"]}, tech, sources)
    assert not ComposeService._selection_accepts({"tags": ["tech"]}, sport, sources)
