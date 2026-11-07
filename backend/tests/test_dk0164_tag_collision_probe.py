"""Characterize a tag that could collide with a future item-kind selector.

The matcher is pure, so these tests build candidates directly. They record
today's behavior only: a selector matches a whole source by its tags, so a
source carrying the word `video` is chosen in full, whatever its items' kinds.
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


def test_a_bare_video_label_now_reads_as_a_kind_word() -> None:
    """The collision hazard, made executable.

    Before kind words existed, a source labelled `video` was selected whole, so
    its articles came too. `video` is now a kind word, so the same label selects
    only video items. A reader's existing custom tag therefore changes meaning,
    which is why a colliding tag is converted into a renameable source label.
    """
    pool = [_cand("mixed", kind="article"), _cand("mixed", kind="video")]
    sources = [_source("mixed", tags=("video",))]

    matched = matches(pool, {"feed": {"tags": ["video"]}}, sources)

    assert [cand.ref.kind for cand in matched] == ["video"]


def test_an_origin_tag_still_selects_a_source_of_articles() -> None:
    pool = [_cand("substacker", kind="article")]
    sources = [_source("substacker", tags=("substack", "article"))]

    matched = matches(pool, {"feed": {"tags": ["substack"]}}, sources)

    assert [cand.ref.kind for cand in matched] == ["article"]
