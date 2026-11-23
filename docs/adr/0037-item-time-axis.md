# ADR-0037: An item's own time axis

> **Expired on 23 November 2026** by the ADR sweep, after the owner retired the previous
> composition direction on 13 November 2026 (`docs/curated-edition-design.md` §13).
> Its rules lived in `app.composition.itemtime` and drove the retired selection window;
> the curated engine does not use them. Its stated status below is historical.

- **Status:** expired (was proposed)
- **Date:** 2026-11-01
- **Deciders:** dkat, agent (TASK-DK0090)
- **Related:** ADR-0036, `docs/composition.md` §2/§3/§5, `docs/plugins.md` §3,
  TASK-DK0087, TASK-DK0088, TASK-DK0089

## Context

The composer ages every item by one clock: `coalesce(published_at,
first_seen_at)` (ADR-0005's window clock, `docs/composition.md` §2 step 2). That
is right for an article — a feed entry is "news" from the moment it was
published, or first seen when the feed gives no date.

It is wrong for an event. The first configured plugin (AllEvents, ADR-0036)
yields `event@1` items whose meaningful time is `payload.starts_at` and whose
`published_at` is absent by nature: a listing has no publish time. Read through
the article clock, an upcoming event was:

- **new only once.** It entered a `24h` section window in the edition composed
  right after its first fetch, and fell out of every later window forever, while
  it was still weeks away;
- **ordered by ingest.** `newest_first` sorted it by when we happened to fetch
  it, so a "what is on" section read as "what was crawled last";
- **filtered in the wrong layer.** An over-event exclusion lived as a SQL
  branch on `payload->>'starts_at'` inside `load_pool`, duplicating the plugin's
  own 12-hour buffer, hard-coding `interval '12 hours'`, bypassing the injected
  clock, and casting JSON text to `timestamptz` unguarded — one drifted payload
  would have failed every edition read.

## Decision

An item type may declare a **time axis**: the payload key that carries the time
that gives the item meaning. `app.composition.itemtime` owns the rules:

1. `EVENT_TIME_KEYS` maps a type to its key — today only `event` →
   `starts_at`. Adding a type is one line.
2. **Parse strictly.** Only a timezone-aware ISO 8601 string counts; anything
   else is `None`, never a guess.
3. **The clock** is the item's own time when it has one, else
   `coalesce(published_at, first_seen_at)`. The window (§2 step 2) and
   `newest_first` read it, so an upcoming event stays in every window until it
   starts.
4. **Current** decides pool membership: an item whose own time is more than
   `ITEM_TIME_GRACE` (12h) in the past is not in the pool. The grace covers an
   unsynchronised source clock: we may print a just-finished event, never drop
   a live one. `load_pool` takes the composer's clock and applies this in
   Python; no SQL string owns a domain constant or a payload's meaning.
5. A new ranker `soonest_first` orders by the axis ascending, and records
   `rank_soonest` with `params.starts_at`. A section chooses it with
   `"rank": "soonest_first"` — the user-facing choice of how an events section
   reads. Items with no axis sort after the dated ones.
6. The plugin states the city's time zone (`all_events` config `timezone`), so
   `starts_at` is a truthful instant and its `today` window is the city's day
   rather than UTC's.

## Consequences

### Positive
- An upcoming event is selectable in every edition until it starts, which is
  what an events source is for.
- One owner for "is this item over", one owner for the clock, and both are
  pure and injectable — the composer stays a deterministic function.
- A drifted payload degrades to "no time axis" instead of failing a read.
- The ranker is additive: no pipeline stage changed, so §2's closed stage list
  and the `DecisionProvider` seam are untouched.

### Negative
- Two clocks exist in the code (`clock`), which a reader must know about; the
  module docstring and `docs/composition.md` §2 carry that.
- `event` items without a parseable start age like articles (they are kept, and
  a `today` window drops them) — a documented degradation, not a guess.
- The seen filter still prints an item once: an events section that wants the
  same upcoming events in every edition sets `repeat: true`. Documented, not
  silently special-cased.

### Neutral
- `ITEM_TIME_GRACE` replaces the plugin's private copy of the same 12 hours. The
  plugin now reports what its listing holds; the composer decides what is over.

## Alternatives considered

- **Store `published_at = starts_at`.** No core change, but it claims the event
  was published then, breaks `cut_window`'s meaning for mixed sections, and
  ranks farthest-future first under `newest_first`.
- **Keep the exclusion in SQL.** Cheapest to write, but two layers own one rule,
  the injected clock is bypassed, and an unvalidated payload can break a read.
- **A new composer stage for "upcoming".** Rejected: §2's stage list is closed,
  and no stage is needed — a field on `ItemRef` plus a ranker is enough.
- **Reuse `repeat: true` alone.** It fixes "prints once", not "ages like an
  article", and it cannot express ordering.

## References

- `backend/app/composition/itemtime.py`, `backend/app/repositories/editions.py`
  (`load_pool`), `backend/app/rankers/__init__.py` (`soonest_first`)
- `plugins/all_events/all_events/__init__.py`, `docs/composition.md` §2/§3/§5
- ADR-0005 (derived value versions), ADR-0036 (the render capability)
