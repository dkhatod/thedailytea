# Composition and provenance

> Source of truth for: composer pipeline, ranker interface, reason codes,
> decision-model seam.

The **composer is a deterministic function**: frozen layout, source snapshot,
candidate pool, seen set and an injected clock in; an edition plus decision
records out. It does no I/O and records its version on every edition.

## 1. Timing

For a scheduled edition the worker enqueues ingest jobs a configurable **lead
time** (default 15 minutes) before the compose time, skipping sources that are
already fresh. The compose job runs on schedule and **does not wait**. It uses
what the pool holds, and a failed or stale source is flagged in the source
snapshot so its slot reads "unavailable" or "last updated yesterday". Compose
jobs carry a dedupe key per profile and slot.

## 2. Pipeline

Per section, in layout order:

1. **Feed match.** Sources = union of the section's `aliases` and `tags`; if
   neither is given, all enabled linked sources. Then filter by `types` if
   given. Candidates are the latest version of each item. Muted and disabled
   sources are excluded.
2. **Window.** Apply the time window (`24h`, `7d`, `today`, and so on),
   measured from `coalesce(published_at, items.created_at)` — never the fetch
   time. Versions are pruned and re-fetched, so a fetch-based clock would make
   an old, undated item look new after every prune; item identity is permanent.
3. **Seen filter.** Drop items already shown in this paper unless
   `repeat: true`. The seen set is keyed per item and matched on the stored
   `canonical_url` as well, so an item that reappears under a new URL is still
   recognised.
4. **Duplicate check.** An item whose `canonical_url` was already selected is
   cut as `duplicate_of`, naming the first source. This is what keeps the same
   article from being shown twice when a site's own feed and an aggregator both
   carry it. Items with no URL (`status_event`) are never duplicates, and
   `repeat: true` sections skip the check because re-reporting is their purpose.
5. **Claim check.** An item already *included* in an earlier section is cut
   here. An item that was cut earlier (for example by a cap) stays available.
6. **Rank.** The section's ranker orders the survivors.
7. **Cap.** Keep the top N. A section without a cap shows everything eligible,
   subject to a global per-edition ceiling (default 200) so editions always stay
   finite.

An item appears at most once per edition; the first section in layout order
wins.

**The stage list is closed.** A new stage is a core change with an ADR. See
`docs/extension-seams.md`.

## 3. Ranker interface

``` python
class Ranker(Protocol):
    async def rank(
        self,
        candidates: Sequence[Candidate],
        ctx: RankContext,
    ) -> list[Ranked]: ...


# Ranked = (item_version_id, score, reasons: list[Reason])   # reasons must be non-empty
```

`RankContext` carries:

- `section_key`: the layout section being composed.
- `now`: the injected clock. Same value the composer uses.
- `profile_id`: the paper being composed.
- `source_priorities`: a mapping from source alias to priority (1 to 5).

Rules:

- A ranker **orders**. It does not filter. Filtering lives in the declarative
  pipeline (feed match, window, seen filter, claim check).
- A ranker **must return a reason for every item**. A contract test enforces
  this for every ranker.
- A ranker **must not do I/O in the MVP**. It reads its inputs, returns its
  output, and touches nothing else. Model calls and network calls belong to the
  reserved `DecisionProvider` stage, which records its answers.

The MVP ships `newest_first` and `source_priority` (priority descending, then
newest).

## 4. Reserved decision-model stage

Between steps 3 and 5. It will take typed questions from a future `curation`
block, apply a user-visible probability threshold and **fail open**, recording
`decision_unavailable` rather than failing the compose.

**The MVP has no `DecisionProvider` implementation.** The stage exists only as
a named gap. No provider registry, no Protocol, no code.

Sources must permit external processing (`allow_external_processing`) before a
hosted provider may see their items. The MVP schema contains only the reserved
`fallback` slot (default `none`, later `older_items` for slow-news days).

## 5. Reason codes

Reasons are stored as `{kind, code, params}`. The UI renders each reason to a
sentence from a template.

**Included reasons.**

| Code | Meaning |
|---|---|
| `matched_feed` | The item came from a source that the section selects. |
| `within_window` | The item is inside the section's time window. |
| `unseen` | The paper has not shown this item before. |
| `rank_newest` | The newest-first ranker placed the item here. |
| `rank_priority` | The source-priority ranker placed the item here. |

**Cut reasons.**

| Code | Meaning |
|---|---|
| `cut_cap` | The section cap removed the item. |
| `cut_window` | The item is outside the section's time window. |
| `cut_seen` | The paper already showed this item. |
| `cut_claimed_by_section` | An earlier section already included the item. |
| `duplicate_of` | The same `canonical_url` was selected from another source. |

Cut records are written only for items that matched a section's feed but were
excluded. **Not every cut is a row.** `cut_window` and `cut_seen` are counted on
the edition (`cut_window_count` / `cut_seen_count`) rather than itemised, because
itemising them would re-record the whole pool on every compose — with a 7-day
window and a daily edition, roughly six times per item. The rows that are written
(`cut_cap`, `cut_claimed_by_section`, `duplicate_of`) are the decisions a reader
can act on, which is also what keeps the "Left out" page readable.

## 6. Writes

One transaction writes the edition, `edition_items`, `edition_cuts` and new
`profile_item_seen` rows, then advances `next_compose_at`. Failure rolls back,
so there are no half-written editions.

If a worker was down, it catches up with **one** edition triggered as
`catchup` and schedules the next future slot. It does not backfill.

## 7. Schedules

Stored in the owner's timezone ("7am on weekdays" means their 7am), with tests
for DST gaps and overlaps.

## 8. Manual runs

"Compose now" creates a real edition showing what is new since the last one.
**Layout previews are dry runs**: they are not stored and do not consume seen
state. Multiple editions per day are allowed (`number` is sequential, latest
wins).

## 9. Quiet days

Empty sections collapse, with an optional per-section message. An edition with
nothing new says so plainly. A paper that can say "that's all" is the anti-FOMO
feature.
