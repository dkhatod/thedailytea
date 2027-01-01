"""The manual press composes the pool as it stands; an empty pool still waits (ADR-0009 am. 01).

Three rules here: when a manual press refreshes first, that a non-empty pool prints while a
background ingest finishes the refresh, and that the edition's source snapshot names a source
holding queued (capped) stories so an omission is stated, never silent.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from app.core.item_ref import ItemRef
from app.repositories.edition_sources import Source
from app.repositories.editions import PoolCandidate, Profile
from app.services.edition_header import edition_header
from app.worker import refreshes_before_compose


def test_a_manual_press_waits_only_for_an_empty_pool_or_a_first_edition() -> None:
    """The exact rule: a manual press refreshes before composing iff the pool is empty
    or the job is a first edition; a non-empty pool composes as it stands and the
    background ingest job finishes the refresh. Scheduled composes never refresh.
    """
    assert refreshes_before_compose(trigger="manual", first_edition=True, pool_empty=True)
    assert refreshes_before_compose(trigger="manual", first_edition=False, pool_empty=True)
    assert not refreshes_before_compose(trigger="manual", first_edition=False, pool_empty=False)
    assert not refreshes_before_compose(trigger="schedule", first_edition=False, pool_empty=True)
    assert not refreshes_before_compose(trigger="catchup", first_edition=False, pool_empty=True)


@dataclass
class Reads:
    async def next_edition_number(self, profile_id: uuid.UUID, *, user_id: uuid.UUID) -> int:
        return 7


def candidate(alias: str, *, story_state: str | None = None) -> PoolCandidate:
    payload: dict[str, object] = {}
    if story_state is not None:
        payload["story"] = {"state": story_state, "url": "https://news.test/a", "words": None}
    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    ref = ItemRef(
        item_id=uuid.uuid4(),
        item_version_id=uuid.uuid4(),
        canonical_url=None,
        published_at=now,
        first_seen_at=now,
        source_alias=alias,
        kind="article",
    )
    return PoolCandidate(
        ref=ref,
        source_id=uuid.uuid4(),
        title="T",
        url="https://news.test/a",
        payload=payload,
        content_hash=b"\x01" * 32,
    )


def paper_source(alias: str, *, next_fetch_at: datetime | None = None) -> Source:
    return Source(
        source_id=uuid.uuid4(),
        name=alias,
        alias=alias,
        priority=1,
        tags=(),
        next_fetch_at=next_fetch_at,
    )


async def test_the_edition_names_a_source_whose_stories_are_queued() -> None:
    """A capped story is owed, not hidden: frozen_sources names the source and its count."""
    profile = Profile(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Paper",
        schedule={"timezone": "UTC"},
    )
    pool = [
        candidate("queued", story_state="capped"),
        candidate("queued", story_state="fetched"),
        candidate("plain"),
    ]
    _number, _day, frozen = await edition_header(
        cast(Any, Reads()),
        profile=profile,
        sources=[paper_source("queued"), paper_source("plain")],
        pool=pool,
        refused={},
        now=datetime(2026, 12, 17, 12, 0, tzinfo=UTC),
    )
    assert frozen["queued"]["pending"] == 1
    assert "pending" not in frozen["plain"]


async def test_the_edition_names_a_source_inside_its_deferral_window() -> None:
    """A source the deadline cut is deferred, never absent: the header names when it is due."""
    profile = Profile(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Paper",
        schedule={"timezone": "UTC"},
    )
    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    when = now + timedelta(minutes=2)
    _number, _day, frozen = await edition_header(
        cast(Any, Reads()),
        profile=profile,
        sources=[paper_source("cut", next_fetch_at=when), paper_source("fine")],
        pool=[],
        refused={},
        now=now,
    )
    assert frozen["cut"]["state"] == "deferred"
    assert frozen["cut"]["next_check_at"] == when.isoformat()
    assert frozen["cut"]["reason"] == {
        "kind": "fetch",
        "code": "deferred",
        "params": {"deferred_s": 120, "next_check_at": when.isoformat()},
    }
    assert frozen["fine"]["state"] == "ok"
    assert "next_check_at" not in frozen["fine"]
