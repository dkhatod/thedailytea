"""Composer selection pipeline (docs/composition.md §2).

The composer is a **deterministic function**: no I/O, no database, no clock of
its own. The clock is injected, so the same inputs always produce the same
edition. This module holds the per-section selection steps:

1. feed match (the caller's pool, already filtered by source/kind)
2. window
3. seen filter
4. duplicate check (cross-source, by canonical URL)
5. cap

Ranking is a separate, pluggable step (`app.rankers`); this module stops before
it and returns the survivors in a stable order.

**Bounded cut volume** (external review, finding 5). `cut_window` and `cut_seen`
are *counters*, not rows. With a 7-day window and a daily edition, writing a
row for every out-of-window or already-seen item would re-record the whole pool
roughly six times per edition. Only exclusions that a reader could act on
(`cut_cap`, `cut_claimed_by_section`, `duplicate_of`) become rows.

**Window clock** (finding 5, ADR-0037). An item's own time axis when its type
declares one (an `event` ages by when it happens, `app.composition.itemtime`),
else `coalesce(published_at, first_seen_at)` — never the fetch time: versions
are pruned and re-fetched, so a fetch-based clock would make an old undated
item look new after every prune.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

from app.composition.itemtime import clock_for

# --- Reasons ---------------------------------------------------------------
# Structured, never prose (docs/composition.md §5). A reason is data, so the
# UI renders the sentence and tests assert the code.


class CutReason(StrEnum):
    """Cut codes (docs/composition.md §5), plus the review's duplicate code."""

    WINDOW = "cut_window"
    SEEN = "cut_seen"
    CAP = "cut_cap"
    UNPLACEABLE = "cut_unplaceable"
    # The paper had no room for it that day (composer-design §9, §15). The item
    # stays unseen, so a later edition can print it.
    MOVED_FOR_SPACE = "cut_moved_for_space"
    CLAIMED_BY_SECTION = "cut_claimed_by_section"
    DUPLICATE_OF = "duplicate_of"


# --- Inputs ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ItemRef:
    """One candidate: the latest version of an item, in the caller's pool."""

    item_id: uuid.UUID
    item_version_id: uuid.UUID
    canonical_url: str | None
    published_at: datetime | None
    first_seen_at: datetime
    source_alias: str
    kind: str
    # The item's own time, when its type declares an axis (an event's start).
    # None for article-like items and for a drifted payload.
    event_at: datetime | None = None

    @property
    def clock(self) -> datetime:
        """The window clock (docs/composition.md §2 step 2).

        The item's own time axis first, so an upcoming event stays selectable
        in every edition until it starts; else `coalesce(published_at,
        first_seen_at)`.
        """
        return clock_for(self.kind, self.event_at, self.published_at, self.first_seen_at)


@dataclass(frozen=True, slots=True)
class SectionSpec:
    """The selection fields of one layout section (docs/layout-and-rendering.md).

    Presentation fields (`span`, `style`, `display`) are not the composer's
    business and are not modelled here.
    """

    key: str
    window: str
    repeat: bool = False
    cap: int | None = None


@dataclass(frozen=True, slots=True)
class CutRecord:
    """A cut that is itemised, with structured params."""

    item_id: uuid.UUID
    code: CutReason
    params: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CutCounters:
    """Counted, not itemised (finding 5).

    The counts describe one section. Two sections over the same pool would count
    the same item twice, so the items behind each count are carried too: the
    paper counts distinct items, not section hits.
    """

    window: int = 0
    seen: int = 0
    window_items: frozenset[uuid.UUID] = frozenset()
    seen_items: frozenset[uuid.UUID] = frozenset()


@dataclass(frozen=True, slots=True)
class Selection:
    """The survivors of one section, plus its cut bookkeeping."""

    included: tuple[ItemRef, ...]
    cuts: tuple[CutRecord, ...]
    counters: CutCounters


# --- Window parsing --------------------------------------------------------

_WINDOW_RE = re.compile(r"^(?P<n>\d+)(?P<unit>[hdw])$")

# A year is far beyond any real window (the largest documented one is `7d`).
# The bound exists because the window string is user-authored layout JSON:
# `timedelta` raises `OverflowError` past ~2.7e6 days, which would surface as
# a 500 on save rather than a validation message. It also keeps `published_at
# - cutoff` from overflowing for far-future timestamps.
_MAX_WINDOW = timedelta(days=366)


def window_delta(window: str) -> timedelta:
    """Parse a window string into a duration.

    Supported: `<n>h`, `<n>d`, `<n>w`, and `today` (the current UTC day).
    An unparseable, zero-width or absurd window is a layout bug, so it raises
    `ValueError` rather than silently selecting everything or nothing.
    """
    if window == "today":
        return timedelta(days=1)
    match = _WINDOW_RE.match(window)
    if not match:
        raise ValueError(f"unknown window: {window!r}")
    try:
        n = int(match.group("n"))
        delta = {
            "h": timedelta(hours=n),
            "d": timedelta(days=n),
            "w": timedelta(weeks=n),
        }[match.group("unit")]
    except (ValueError, OverflowError) as exc:
        # Covers `int()` on an absurd digit string and `timedelta` overflow.
        raise ValueError(f"unknown window: {window!r}") from exc
    if delta <= timedelta(0) or delta > _MAX_WINDOW:
        raise ValueError(f"window out of range: {window!r}")
    return delta


# --- The pipeline ----------------------------------------------------------


def select(
    *,
    section: SectionSpec,
    pool: list[ItemRef],
    seen: frozenset[uuid.UUID],
    now: datetime,
    seen_canonical_urls: frozenset[str] = frozenset(),
    ignore_window: bool = False,
) -> Selection:
    """Run the selection steps for one section.

    The pool is assumed already filtered by feed match (step 1) by the caller,
    which owns source/tag resolution. This function owns steps 2-4 and the cap.

    `seen_canonical_urls` extends the seen check to canonical URLs
    (docs/composition.md §2 step 3): an item that reappears under a new
    external id and URL is still recognised as seen when its canonical URL
    was already shown.

    `ignore_window` drops step 2 for the whole pool. The preview's *fullest*
    view asks what a section looks like when it is full, which is a question
    about everything its sources hold, not about the last seven days
    (TASK-DK0123). A compose never passes it.
    """
    cutoff = now - window_delta(section.window)

    included: list[ItemRef] = []
    cuts: list[CutRecord] = []
    window_cut = 0
    seen_cut = 0
    seen_urls: set[str] = set()

    window_items: set[uuid.UUID] = set()
    seen_items: set[uuid.UUID] = set()
    for candidate in pool:
        # --- 2. window -------------------------------------------------
        if not ignore_window and candidate.clock < cutoff:
            window_cut += 1
            window_items.add(candidate.item_id)
            continue

        # --- 3. seen ---------------------------------------------------
        # `repeat: true` opts out of the seen check by design: a section like
        # "arriving today" reports the same items every edition.
        if not section.repeat and (
            candidate.item_id in seen
            or (
                candidate.canonical_url is not None
                and candidate.canonical_url in seen_canonical_urls
            )
        ):
            seen_cut += 1
            seen_items.add(candidate.item_id)
            continue

        # --- 4. duplicate check (cross-source, by canonical URL) -------
        # Items with no URL are never duplicates: `canonical_url` is nullable
        # because `status_event` items have no URL (d3).
        if not section.repeat and candidate.canonical_url is not None:
            if candidate.canonical_url in seen_urls:
                cuts.append(
                    CutRecord(
                        item_id=candidate.item_id,
                        code=CutReason.DUPLICATE_OF,
                        params={"canonical_url": candidate.canonical_url},
                    )
                )
                continue
            seen_urls.add(candidate.canonical_url)

        included.append(candidate)

    # --- 5. cap ----------------------------------------------------------
    if section.cap is not None and len(included) > section.cap:
        for dropped in included[section.cap :]:
            cuts.append(CutRecord(item_id=dropped.item_id, code=CutReason.CAP))
        included = included[: section.cap]

    return Selection(
        included=tuple(included),
        cuts=tuple(cuts),
        counters=CutCounters(
            window=window_cut,
            seen=seen_cut,
            window_items=frozenset(window_items),
            seen_items=frozenset(seen_items),
        ),
    )
