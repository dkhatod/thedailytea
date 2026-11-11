# Replay gap: what a past day cannot be re-composed from

Status: measurement only. No code, no proposal. The architecture question is
ADR-0072's (§5c–§5d). This file answers one thing: for each input
`ComposeService.plan()` reads, does a stored edition plus its snapshots still
hold it?

**Verdict.** Replay needs the candidate pool, the content of the candidates that
did not print, and the source tags each feed routed by; today it has the layout,
the clock, the source snapshot, the seen set and what printed.

## Method

Read the reads, not the tables. Every input below is named at its call site in
`backend/app/services/compose.py:plan()` (or in the repository read that serves
it), then matched against what a compose freezes (`editions.frozen_layout`,
`editions.frozen_sources`, `editions.geometry`, `editions.type_spec`,
`edition_items`, `edition_cuts`, `profile_item_seen`) as documented in
`docs/data-model.md` §5–§6. Read-only: no rows were written.

## The inputs

| # | Input `plan()` reads | Where it is read | Status | Why |
|---|---|---|---|---|
| 1 | `now` — the clock every window, freshness and date rule uses | `plan(now=…)` argument | **frozen** | `editions.composed_at` holds the injected value |
| 2 | Owner timezone, and the local date it derives | `_owner_timezone`, `_local_date` | **recoverable** | `editions.local_date` holds the outcome; `profiles.schedule` itself is mutable |
| 3 | The layout: sections, feeds, windows, caps, ranks, overflow | `read_profile`/`lock_profile`, or a caller draft | **frozen** | `editions.frozen_layout` is the layout that was solved |
| 4 | The page it is solved on: geometry, type spec | `geometry_from_layout`, `type_spec_from_layout` | **frozen** | `editions.geometry`, `editions.type_spec`, `editions.layout_schema` |
| 5 | Each source's identity, alias, name and priority | `load_sources` | **frozen** | `frozen_sources[alias]` |
| 6 | Which source links are live (enabled, not archived, not muted) | `load_sources` WHERE clause | **frozen** | the surviving aliases are exactly `frozen_sources` |
| 7 | Each source's **tags** — the only thing a `feed.tags` filter routes by | `load_sources` (`s.tags`) | **missing** | never frozen; `sources.tags` is mutable, so a later tag edit re-routes a past day's feeds |
| 8 | The **candidate pool**: which item versions were in play | `load_pool` | **missing** | no table holds it. It is rebuilt from the latest live version per item, and retention prunes what no edition printed |
| 9 | Each candidate's content: title, url, published_at, type, payload, canonical_url | `load_pool` | **frozen** only for what printed | `edition_items.item_version_id` has `ON DELETE RESTRICT` and `item_versions` is append-only |
| 10 | … for a candidate that did **not** print (window, seen, cap beyond the stored cut kinds) | `load_pool` | **missing** | `edition_cuts` snapshots title and URL for `cut_cap`/`cut_claimed_by_section`/`duplicate_of` only; window and seen cuts are counters |
| 11 | The paywall verdict per candidate (`refused`/`printable`) | `verdict(classify(payload))` | **missing** per item | the tally is frozen per source (`frozen_sources[alias].paywall`), the items are not |
| 12 | The seen set — `item_id` and `canonical_url` | `load_seen` | **recoverable** | rows are permanent per profile and carry `first_seen_at`, so an as-of filter is expressible; no such read exists, and a pruned row is gone |
| 13 | The edition number | `next_edition_number` | **frozen** | `editions.number` |
| 14 | The trigger | `plan(trigger=…)` argument | **frozen** | `editions.trigger` |
| 15 | The composer and the rankers' code | `COMPOSER_VERSION`, `RANKERS` | **frozen** as a name | the version string is stored; the code it names is not |

Counts: **9 frozen, 2 recoverable, 4 missing.**

## What a snapshot exported from `edition_items` can answer

It answers *what the paper printed*, exactly: page, row, column, block, part and
the item version behind each row. Re-rendering the page needs nothing else —
that is why the edition is immutable and the reader is stable.

It cannot answer *what the paper could have printed*. Selection chose one
candidate out of a pool no row records (8), so a re-run over today's tables
selects from a different pool and returns a different paper. The gap is
supply, not time. A clock filter on `profile_item_seen` (12) removes one of the
two reasons a re-run diverges; the pool is the other and the larger one.

## What the smallest honest replay would require

Three things, in order of cost:

1. **The pool the composer read** — per candidate: item version, source alias,
   the fields the pool carries (title, url, published_at, type, canonical_url,
   payload) and the paywall verdict. Requirement: it must be readable as of a
   clock, so retention cannot remove what a replay still needs.
2. **The routing inputs the pool is filtered by** — `sources.tags` at compose
   time (7), or the pool records the routing outcome instead.
3. **An as-of read of the seen set** (12), ordered against the composed clock.

The layout (3), the page (4), the source snapshot (5)–(6), the printed content
(9), the clock (1), the number (13) and the trigger (14) need no new work: a
stored edition already holds them.
