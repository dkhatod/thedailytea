"""Composer selection pipeline (docs/composition.md §2).

**Written before the implementation** (TDD, TASK-0006 code rules). These tests
encode the review's accepted rules and the doc's pipeline; they fail until
`app.composition.pipeline` exists.

The composer is a deterministic function (docs/composition.md): a frozen
layout, a candidate pool, a seen set and an injected clock in; inclusions and
cut decisions out. No I/O, no database — which is what makes the pipeline
testable in `verify-fast`.

Rules under test, from the accepted external review (TASK-0005 §5A):

- **Duplicate check by canonical URL (findings 3, 5).** The same article from
  two sources must not appear twice, joined on `canonical_url`.
- **`repeat: true` skips the seen and duplicate checks (finding 3).** A
  "parcels arriving today" section reports its items again and again by design.
- **Window clock (finding 5).** The window is measured from
  `coalesce(published_at, items.created_at)`, never `fetched_at`: versions are
  pruned and re-fetched, so an undated item must not look new.
- **The item's own time axis (ADR-0037).** A type that declares one (an
  `event` starts at `payload.starts_at`) is aged by when it *happens*, so an
  upcoming event stays inside every window until it starts.
- **Bounded cut volume (finding 5).** `cut_window` and `cut_seen` are
  *counters*, not rows; only unseen in-window exclusions are itemised.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.composition.pipeline import (
    CutReason,
    SectionSpec,
    select,
)
from app.core.item_ref import ItemRef

NOW = datetime(2026, 10, 9, 12, 0, tzinfo=UTC)


def item(
    *,
    canonical_url: str | None = None,
    published_at: datetime | None = None,
    first_seen_at: datetime | None = None,
    source_alias: str = "a",
    kind: str = "article",
) -> ItemRef:
    """A pool item, with sensible defaults."""
    return ItemRef(
        item_id=uuid.uuid4(),
        item_version_id=uuid.uuid4(),
        canonical_url=canonical_url,
        published_at=published_at,
        first_seen_at=first_seen_at if first_seen_at is not None else NOW - timedelta(hours=1),
        source_alias=source_alias,
        kind=kind,
    )


def spec(**overrides: object) -> SectionSpec:
    """A lead section selecting everything, with per-test overrides."""
    base: dict[str, object] = {"key": "lead", "window": "24h"}
    return SectionSpec(**{**base, **overrides})  # type: ignore[arg-type]


# --- Duplicate detection by canonical URL (finding 3) -----------------------


def test_same_canonical_url_from_two_sources_is_a_duplicate() -> None:
    """The aggregator and the site's own feed carry the same article.

    Joined on `canonical_url`, the second is cut as a duplicate rather than
    shown twice. This is the whole point of storing `canonical_url` (d3).
    """
    url = "https://example.test/story"
    result = select(
        section=spec(),
        pool=[
            item(canonical_url=url, source_alias="site"),
            item(canonical_url=url, source_alias="aggregator"),
        ],
        seen=frozenset(),
        now=NOW,
    )

    assert len(result.included) == 1, "the same URL must appear once"
    assert len(result.cuts) == 1
    assert result.cuts[0].code is CutReason.DUPLICATE_OF
    assert result.cuts[0].params["canonical_url"] == url


def test_distinct_canonical_urls_are_not_duplicates() -> None:
    """Two different articles both survive."""
    result = select(
        section=spec(),
        pool=[
            item(canonical_url="https://example.test/a"),
            item(canonical_url="https://example.test/b"),
        ],
        seen=frozenset(),
        now=NOW,
    )

    assert len(result.included) == 2
    assert result.cuts == ()


def test_items_without_a_url_are_never_duplicates() -> None:
    """`status_event` items have no URL; `canonical_url` is nullable by design.

    Two unURLed items must not collapse into one another — which is why the
    index is partial on `IS NOT NULL` (d3).
    """
    result = select(
        section=spec(),
        pool=[item(canonical_url=None), item(canonical_url=None)],
        seen=frozenset(),
        now=NOW,
    )

    assert len(result.included) == 2


# --- The seen check, and `repeat: true` (finding 3) -------------------------


def test_seen_item_is_cut_and_counted() -> None:
    """An item the paper already showed is excluded.

    `cut_seen` is a **counter**, not a row (finding 5): with a 7-day window and
    a daily edition, itemising every seen item would re-record the whole pool
    roughly six times.
    """
    pool = [item(), item()]
    result = select(
        section=spec(),
        pool=pool,
        seen=frozenset({pool[0].item_id}),
        now=NOW,
    )

    assert [i.item_id for i in result.included] == [pool[1].item_id]
    assert result.counters.seen == 1
    assert result.cuts == (), "seen exclusions are counted, not itemised"


def test_repeat_true_skips_the_seen_check() -> None:
    """A `repeat: true` section shows its items again ("arriving today")."""
    pool = [item()]
    result = select(
        section=spec(repeat=True),
        pool=pool,
        seen=frozenset({pool[0].item_id}),
        now=NOW,
    )

    assert len(result.included) == 1
    assert result.counters.seen == 0


def test_repeat_true_also_skips_the_duplicate_check() -> None:
    """`repeat: true` opts out of both filters, not just the seen one."""
    url = "https://example.test/same"
    result = select(
        section=spec(repeat=True),
        pool=[
            item(canonical_url=url, source_alias="a"),
            item(canonical_url=url, source_alias="b"),
        ],
        seen=frozenset(),
        now=NOW,
    )

    assert len(result.included) == 2


# --- Window clock (finding 5) ----------------------------------------------


# --- The item's own time axis (ADR-0037) ------------------------------------


def event_item(*, starts_in: timedelta, seen: timedelta = timedelta(0)) -> ItemRef:
    """An `event` candidate that starts `starts_in` from NOW, first seen `seen` ago."""
    return ItemRef(
        item_id=uuid.uuid4(),
        item_version_id=uuid.uuid4(),
        canonical_url=f"https://example.test/event/{starts_in}",
        published_at=None,
        first_seen_at=NOW - seen,
        source_alias="events",
        kind="event",
        event_at=NOW + starts_in,
    )


def test_an_upcoming_event_is_inside_the_window_however_old_it_is() -> None:
    """An event first fetched a week ago and starting in a fortnight is still
    "upcoming": a `24h` section must include it. Under the article clock it was
    cut_window for good after one day (ADR-0037)."""
    result = select(
        section=spec(window="24h"),
        pool=[event_item(starts_in=timedelta(days=14), seen=timedelta(days=7))],
        seen=frozenset(),
        now=NOW,
    )
    assert len(result.included) == 1
    assert result.counters.window == 0


def test_an_article_with_the_same_timestamps_is_out_of_the_window() -> None:
    """The axis is per type: an article that old stays cut."""
    article = item(published_at=None, first_seen_at=NOW - timedelta(days=7))
    result = select(section=spec(window="24h"), pool=[article], seen=frozenset(), now=NOW)
    assert result.included == ()
    assert result.counters.window == 1


def test_a_started_event_leaves_the_window_by_its_start() -> None:
    """An event that started two days ago is outside a `24h` window even
    though it was fetched an hour ago."""
    result = select(
        section=spec(window="24h"),
        pool=[event_item(starts_in=timedelta(days=-2), seen=timedelta(hours=1))],
        seen=frozenset(),
        now=NOW,
    )
    assert result.included == ()
    assert result.counters.window == 1


def test_window_uses_published_at_when_present() -> None:
    """An item published outside the window is cut, even if fetched recently."""
    result = select(
        section=spec(window="24h"),
        pool=[item(published_at=NOW - timedelta(hours=48))],
        seen=frozenset(),
        now=NOW,
    )

    assert result.included == ()
    assert result.counters.window == 1


def test_window_falls_back_to_first_seen_for_undated_items() -> None:
    """An undated item is measured from its identity, not its fetch.

    Versions are pruned and re-fetched, so `fetched_at` would make an old,
    undated item look new after every prune. `items` identity is permanent,
    which is why the clock is `coalesce(published_at, items.created_at)`.
    """
    result = select(
        section=spec(window="24h"),
        pool=[item(published_at=None, first_seen_at=NOW - timedelta(hours=48))],
        seen=frozenset(),
        now=NOW,
    )

    assert result.included == ()
    assert result.counters.window == 1


def test_window_counts_are_not_itemised() -> None:
    """Out-of-window items are counted, not written as cut rows (finding 5)."""
    result = select(
        section=spec(window="24h"),
        pool=[item(published_at=NOW - timedelta(days=9)) for _ in range(5)],
        seen=frozenset(),
        now=NOW,
    )

    assert result.counters.window == 5
    assert result.cuts == ()


@pytest.mark.parametrize("window", ["", "24", "h", "24y", "-1h", "24H", "every day"])
def test_unknown_window_is_rejected(window: str) -> None:
    """A layout value the composer cannot interpret is an error, not a default.

    Silently treating it as "no window" would publish everything ever fetched;
    treating it as "zero window" would publish nothing. Both are worse than
    failing loudly on a value the user can fix.
    """
    with pytest.raises(ValueError, match="window"):
        select(section=spec(window=window), pool=[item()], seen=frozenset(), now=NOW)


@pytest.mark.parametrize("window", ["999999999999999999999999h", "999999999999999999d"])
def test_absurd_window_is_rejected_not_overflow(window: str) -> None:
    """A window too large for a timedelta raises ValueError, not OverflowError.

    The value comes from user-authored layout JSON, so it is untrusted input:
    an uncaught OverflowError would be a 500 on save instead of a validation
    message. A year is already far beyond any real window.
    """
    with pytest.raises(ValueError, match="window"):
        select(section=spec(window=window), pool=[item()], seen=frozenset(), now=NOW)


@pytest.mark.parametrize("window", ["0h", "0d"])
def test_zero_window_is_rejected(window: str) -> None:
    """A zero-width window would silently publish nothing. Reject it."""
    with pytest.raises(ValueError, match="window"):
        select(section=spec(window=window), pool=[item()], seen=frozenset(), now=NOW)
