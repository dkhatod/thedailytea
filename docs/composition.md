# Composition and provenance

> **Partly expired (13 November 2026).** These sections describe the previous composition
> direction and are kept only until the code changes: §5 reason codes, §9 the index row,
> §10 quiet days and the masthead window, §11 the global ceiling. See
> `docs/curated-edition-design.md` §13.

> **Superseded for the page model: [ADR-0073](adr/0073-the-printed-page-is-the-witness.md) —
> the printed page is the witness.** The pipeline in §1–§2 and the ranker interface are still
> the shipping path; the pagination and reason-code vocabulary in §4–§6 describes the legacy
> page model.
>
> Use for the ranker interface and decision-model seam. For current page decisions see [engine decisions](composition-engine-decisions.md).

The **composer is a deterministic function**: frozen layout, source snapshot,
candidate pool, seen set and an injected clock in; an edition plus decision
records out. It does no I/O and records its version on every edition.

## 1. Timing

For a scheduled edition the worker enqueues an ingest job for the paper a
configurable **lead time** (`ingest_lead_time_minutes`, default 15 minutes)
before the compose time. It fetches the paper's sources concurrently, under a
deadline, skipping sources whose last run succeeded inside the lead window. The compose job runs on schedule and **does not wait**. It uses
what the pool holds, and a failed or stale source is flagged in the source
snapshot so its slot reads "unavailable" or "last updated yesterday". Compose
jobs carry a dedupe key per profile and slot.

## 2. Pipeline

Per section, in layout order:

0. **The paper's overflow choice.** `layout.overflow` says what a section does
   when it runs past its page allowance (ADR-0047). `strict` — the meaning of an
   absent key — cuts the extra items as `cut_moved_for_space` with
   `params.reason: "budget"`; they stay unseen, so a later edition can print
   them. `continue` prints them at the back of the paper instead, keeping their
   own section key, until the edition's ceiling cuts what still does not fit.
   A new paper ships `continue`.
1. **Feed match.** Sources = union of the section's `aliases` and `tags`; if
   neither is given, all enabled linked sources. Candidates are the latest
   version of each item. Muted and disabled sources are excluded.

   The pool holds only what the paper may **print** (ADR-0070): an item whose
   stored body the paper cannot prove is the whole post — a paywalled preview,
   or a post whose paywall proof was lost — is not a candidate, and the edition
   freezes the count per source in `frozen_sources[alias].paywall`. The rule is
   applied when the pool is read, not here, because every later pass (the
   archive fill, the hand-back, the sketch) reads that same pool.

   A tag is a word on a source (ADR-0046). Every new source is seeded with the
   word for where it came from — `substack`, `feed`, or a plugin's id — and with
   the kind its plugin emits (`article` for a feed, `event` for an events
   plugin), so a section can route to articles without the reader naming
   anything. The item-kind *filter* is gone: a kind is one more tag, and a
   renderer that draws a video badly in a lead module is fixed in the renderer.
2. **Window.** Apply the time window (`24h`, `7d`, `today`, and so on),
   measured from the item's **window clock** — never the fetch time. Versions
   are pruned and re-fetched, so a fetch-based clock would make an old, undated
   item look new after every prune; item identity is permanent.

   The clock is **type-declared** (ADR-0037, `app.composition.itemtime`): a
   type names the payload key that carries its own time, and that time wins.
   Today only `event` does (`payload.starts_at`). So an event is aged by when
   it *happens*: an event three weeks out stays inside every window until it
   starts, and one that has started leaves the window by its start. Every
   other type uses `coalesce(published_at, items.created_at)`.

   An item whose own time is well past (an event that already happened) is not
   in the pool at all: the same module decides that, with the composer's
   injected clock and a grace buffer for an unsynchronised source clock.
3. **Seen filter.** Drop items already shown in this paper unless
   `repeat: true`. The seen set is keyed per item and matched on the stored
   `canonical_url` as well, so an item that reappears under a new URL is still
   recognised.
4. **Duplicate check.** An item whose `canonical_url` was already selected is
   cut as `duplicate_of`, naming the first source. Items with no URL
   (`status_event`) are never duplicates, and `repeat: true` sections skip the
   check because re-reporting is their purpose.

   Selection registers a URL when a section **selects** a story, not when the walk
   prints it, so the check can cut the only copy: if that section then sheds the
   story for space, the paper prints no copy while the twin stays cut. After the
   solve, the composer therefore **releases** such a cut — offering that item back
   to a block in its own section, solving once, and keeping the new paper only
   when the item prints and nothing that printed left to make room (ADR-0056).
5. **Claim check.** An item included as a **full placement** in an earlier
   section is cut here as `cut_claimed_by_section`. A claim comes from what the
   paper **printed**, not from what a section selected: after the solve, a story
   its claimant shed **for space** (`params.reason` of `"budget"` or
   `"front_page"`) is offered to the **first later section** whose feed reaches
   it, and that section prints it after its own stories (ADR-0052). One extra
   solve, never a chain: a refusal there is final. A block receives a
   hand-back only below its authored `max`, because a cap is editorial capacity,
   not a page budget. A story that printed anywhere
   is not on the Left out page and is marked seen. An item that was cut for any
   other reason (for example by a cap) stays available. **Teasers and pointer
   entries do not count as claims.** A story may appear as a full placement in
   one section and as a pointer entry in another section's directory module;
   the pointer entry is an additional placement that names its target. This
   preserves the "one full placement per edition" rule while allowing a front
   page to signpost the interior.
6. **Rank.** The section's ranker orders the survivors.
7. **Cap.** For a capped section, reserve one eligible item per non-Contents
   block in block order, then fill blocks in order, up to their limits and the
   section cap. Ranking orders the candidates within each block. A section
   without a cap is subject to a global per-edition ceiling (default 200). See
   §10.

   **A block's archive fill runs after the cap.** A block that asked for it
   (`allow_archive: true`) and printed fewer items than its `max` takes the
   difference from items **older than the section's window that never printed**,
   in rank order, never displacing an item the window gave it (ADR-0059). The
   fill is bounded by the block's `max`, the section's `cap` and the edition
   ceiling, and it refuses an item another section claimed, one inside the
   window, and one on a `contents` block — a pointer names a story another
   section prints, so it has no items of its own to fill. An item the fill
   prints is not a window cut: the edition's `cut_window_count` stops counting
   it, because the paper printed it.

**Sections without a selection rule** (`selection.special: "back_page"`) skip
steps 1–7. Their modules read from edition state — the cut list, the end
marker — after all other sections have been composed.

Then, edition-wide:

8. **Pagination.** After every section has claimed its items, assign each claim
   to specific pages and slots. Split items that overflow their module into
   `part n/N` segments; write `continued_from_page` and `continues_on_page`
   onto the placement. The front-page jump is expressed here: a claim may be
   split so its first part occupies the `lead` module on A1 and its remainder
   occupies a slot in a later section. Pagination is deterministic and
   I/O-free; measurement uses `length_hint` from item metadata.
9. **Pointer resolution.** Pointer and directory modules are filled by reading
   the placement map after pagination. A pointer may target only a **full
   placement not on the pointer module's own page**. A pointer to a claim that
   does not exist is not written; the source item is cut as `cut_cap` with
   `params: { source: "dangling_pointer" }` so the reason is visible. Pointer
   resolution runs after pagination because targets are not known until pages
   are assigned.

An item appears as a full placement **at most once per edition**; the first
section in layout order wins. Additional placements (teasers, blurbs) may
reference that claim.

**The stage list is closed.** Adding a stage is a core change with an ADR.
Pagination and pointer resolution were added in the schema-2 design and are
recorded in `docs/decisions.md` (#21). They run inside the composer, remain
I/O-free, and are not an extension seam.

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

The MVP ships three:

- `newest_first` — by the window clock, descending (so an event's own start
  order it, not its ingest time).
- `soonest_first` — by the item's own time axis, ascending: the ranker an
  "upcoming" section wants ("what is next", not "what arrived last"). Items
  with no time axis keep the newest order among themselves and sort after the
  dated ones, so a mixed section stays stable.
- `source_priority` — priority descending, then newest.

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
| `matched_feed` | The item came from a source selected by the section or its block. The `block` parameter names the block when its selection extends beyond the section feed. |
| `within_window` | The item is inside the section's time window. |
| `archive` | The item is **outside** the section's time window and the block's `allow_archive` fill took it: it never printed, and the block had a spare slot. `params.window` names the look-back it beat (ADR-0059). |
| `unseen` | The paper has not shown this item before. |
| `placed_by_block` | The block this placement belongs to had room for the item. `params.block` names it (design §15). |
| `rank_newest` | The newest-first ranker placed the item here. |
| `rank_soonest` | The soonest-first ranker placed the item here. `params.starts_at` names the item's own time (null for an item with no time axis). |
| `rank_priority` | The source-priority ranker placed the item here. |

**Cut reasons.**

| Code | Meaning |
|---|---|
| `cut_cap` | A cap removed the item. `params.source` names which: `"section"`, `"module"`, `"ceiling"`, or `"dangling_pointer"`. |
| `cut_unplaceable` | The layout could not fit an indivisible body block; `params.section` names the attempted section. The item was not printed or marked seen. |
| `cut_moved_for_space` | The paper had no room for the item that day: its section had spent its pages (`"budget"`), the edition reached its page ceiling (`EDITION_PAGES_MAX`, `"ceiling"`), the item could not start under the nameplate (`"front_page"`), the block's authored size was spent (`"height"`, ADR-0044), or opening another page could not move the paper (`"opening"`, ADR-0052). `params.block` names the block and `params.reason` the cause. The item was not printed or marked seen, so a later edition may print it. |
| `cut_moved_for_space` (`partial`) | The same code with `params.partial = true`: the item printed at least one part and the rest was cut for space. The page carries the foot line (`display.truncated`), so no Left out row is written. |
| `cut_window` | The item is outside the section's time window. |
| `cut_seen` | The paper already showed this item. |
| `cut_claimed_by_section` | A later section selected this item while an earlier section held the claim, and that earlier section printed it. A claim the earlier section shed **for space** is released to one later section instead (ADR-0052). |
| `duplicate_of` | The same `canonical_url` was selected from another source (ADR-0056 releases the cut when the paper prints no copy of that URL). |

**Curated page finding.**

| Code | Meaning |
|---|---|
| `picture_binding.unbound` | A desk picture printed without its own headline in the same page group. `params.item` names the story and `params.group` the cell that failed. |

Cut records are written only for items that matched a section's feed but were
excluded. **Not every cut is a row.** `cut_window` and `cut_seen` are counted
on the edition (`cut_window_count` / `cut_seen_count`) rather than itemised,
because itemising them would re-record the whole pool on every compose — with a
7-day window and a daily edition, roughly six times per item. The rows that are
written (`cut_cap`, `cut_claimed_by_section`, `duplicate_of`) are the decisions
a reader can act on, which is also what keeps the "Left out" page readable.

**Pagination and pointer cuts** (`cut_cap` with `params.source` of `"module"`,
`"ceiling"`, or `"dangling_pointer"`) are itemised, because a reader can act on
each: a module cap truncation is a story the paper chose not to run, a ceiling
overage is a story the paper chose not to fit, and a dangling pointer is an
item the composer could not place. These are the same category as `cut_cap`.

**Paper status reasons** (ADR-0044). `GET /v1/profiles/{id}/status` returns at
most one status reason (`kind: "paper_status"`) and notes on the latest edition
(`kind: "edition_note"`). They are derived on every read from the worker
heartbeat, `profiles.next_compose_at`, the paper's latest due scheduled compose
job, and its latest edition; nothing is stored. When more than one status
applies, the first in this table wins. A job is settled, and raises nothing,
once an edition was composed at or after it was due.

| Code | Meaning |
|---|---|
| `press_stopped` | No worker heartbeat within 60 s: no paper can be made. |
| `unavailable` | The catch-all for what the reader cannot fix: no next slot, a `dead` job, or a failed job whose error is not `compose_failed`. `params.ref` is a short code such as `no_schedule` or `dead:<job id>`; it carries no content. |
| `edition_failed` | The slot's compose job failed with `compose_failed`. `params.next_compose_at` is the next slot. |
| `running_late` | The slot passed and its edition is not here yet. `params.slot` is the slot. |
| `catchup` (note) | The latest edition was a catch-up (`trigger = catchup`). `params.edition_number`, `params.composed_at`. |

## 6. Writes

One transaction writes the edition, `edition_items`, `edition_cuts` and new
`profile_item_seen` rows. Failure rolls back, so there are no half-written
editions. Compose does not move `next_compose_at`: the scheduler owns it (§7).

The column values are built in one place, `app.services.edition_writer`
(ADR-0054): a phase decides *what* prints and *why*, and asks the writer for the
row, so no phase writes a stored shape by hand.

## 7. Schedules

A schedule is a set of ISO weekdays plus one local time (`HH:MM`), stored in
the owner's account timezone ("7am on weekdays" means their 7am). There is no
free interval and no second time per day. `app.core.schedule` owns the slot
computation; the API, the scheduler and paper creation all call it.

**DST.** A wall time that does not exist (spring forward) fires at the first
valid instant after the gap, which is the transition instant. A wall time that
happens twice (fall back) fires once, at its first occurrence. Slots are
stored and compared in UTC. This rule was unspecified before; it is defined
under `schedule_schema` 1 because the stored data did not change, only the
instant a gap slot resolves to.

**The scheduler** runs on every worker tick (`app.services.scheduler`). A
paper is due when `next_compose_at - lead <= now`. In one transaction, with
`FOR UPDATE SKIP LOCKED` on the paper row, it enqueues an `ingest` job at
`slot - lead` (never before now) and a `compose` job at the slot, then moves
`next_compose_at` to the next slot. Archived papers and disabled users are
skipped. A paper with no `next_compose_at` is given its next future slot.

**Catch up once.** A slot that passed more than the catch-up grace before the
scheduler saw it (the worker was down) gives one ingest and one compose with
`trigger = catchup`, run now; `next_compose_at` becomes the next future slot.
Missed slots are not backfilled. A scheduled compose that starts more than
the grace after its slot is also labelled `catchup`. The grace is the lead
time, with a floor of five minutes.

**"Updated"** means a new edition is waiting when the user next visits. The
MVP has no push or email notifications. The settings page and the edition
page show the next compose time in the owner's timezone.

## 8. Manual runs

"Compose now" creates a real edition showing what is new since the last one.
**Layout previews are dry runs**: they are not stored and do not consume seen
state. Multiple editions per day are allowed (`number` is sequential, latest
wins).

## 9. The index row, and why furniture yields

The paper prints one index line on its first page: `Inside · Front Page A1 ·
Latest B3 · Art C1` (ADR-0048). The composer charges its row before the page is
solved, because a row taken afterwards would move every page below it and make
the line wrong on the day it printed.

That row is a real cost on the paper's most valuable page. So furniture yields to
the news: if the front page cannot start its lead in the rows the index leaves,
the composer solves again without it and keeps the wider paper. The signal is a
`cut_moved_for_space` cut with `params.reason = "front_page"`. The index then
prints only when the map was affordable, and the renderer draws it from the rows
the composer reserved.

## 10. Quiet days and the masthead window

A quiet section prints no band and no page: the composer leaves the sheet where
it is for the next section, so paper is never spent on a section that had
nothing. The edition page and the reader's chrome name the sections that printed
nothing, with each section's own `empty` copy (TASK-DK0102), and so does the
paper: the composer charges one row for that line at the top of the next section
that prints, and stores the row with the edition (`editions.notes`, ADR-0047). An edition with nothing new says so plainly. A
paper that can say "that's all" is the anti-FOMO feature.

**The masthead describes the edition's window, not any one section's.** The
edition's window is derived from the schedule (daily, weekly, and so on).
Sections may use shorter or longer windows in their own selection rules; when a
section's window differs from the edition's, the difference is shown on the
section's header, not the masthead. `editions` stores the edition window
separately (`window_start`, `window_end`); per-section windows live in the
frozen layout.

## 11. The global ceiling and The Wire

The global per-edition ceiling (`editions.ceiling`, default 200) applies to
every paper. A section that declares no cap (such as The Wire's single section)
fills pages until it reaches the ceiling. Items beyond the ceiling are cut as
`cut_cap` with `params: { source: "ceiling" }` and surfaced on the last page as
a compact list — this is the one place cut items render on the page rather than
in a "Left out" section.

The paper's owner may raise their ceiling in paper settings; the new ceiling
applies from the next edition. Existing editions keep their frozen cuts. The
promise of The Wire is not "unlimited"; it is "nothing hidden" (see
`docs/layout-and-rendering.md` §4).
