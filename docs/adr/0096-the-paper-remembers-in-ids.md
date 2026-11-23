# ADR-0096: the paper remembers in ids, and two numbers ride the edition it already stores

- **Status:** accepted (owner, 22 November 2026: Previously and Update reach the same series and the same item only; settings show counts plus "Forget what I opened"; an outcome is opening the article in the reader from the paper)
- **Date:** 2026-11-22
- **Deciders:** the owner (design §2 signal 5, §7.3, §9 item 5, §12.7, §14.4); drafted by
  `MemoryADR` for `TASK-DK0464`
- **Related:** ADR-0088 and amendment 10 (§4 stories), ADR-0089 (an edition stores its page
  plans), `docs/curated-edition-design.md` §2 signal 5, §7.2, §7.3, §9 item 5, §11, §12.7,
  §14.4, `docs/data-model.md` §8 (retention), `docs/extension-seams.md` §2 item 6,
  `docs/schema.md` §3.4–§3.5, `harness-local/agent-workflow/evidence/r11-stories/phase1-handoff.md`

## Context

A paper that curates itself must know what it printed before. Three wanted features need one
missing thing — a durable, user-scoped record of what earlier editions printed and what the
reader did with them:

1. **The day factor.** §14.4 step 3 gives each desk `f = clamp(W_today / W_usual, 0.5, 2)`, where
   `W_usual` is that sum averaged over the last 14 editions. No such history exists, so the factor
   is pinned: `editor/desk_plan.py:76-79` sets `factors = dict.fromkeys(READING_DESKS, 1.0)` with
   the comment "no desk-weight history exists yet". `editor/ledger.py:62-79` and `_day_factor`
   already clamp and apportion a factor when one arrives; only the input is missing.
2. **"Previously" / "Update".** §12.7 asks for the date the paper printed the part before, beside
   an episode; §2 signal 5 asks the edition to know what earlier editions showed. Today an edition
   is composed as if it were the first.
3. **Outcomes.** §7.3 makes "which featured items the reader opened" the measure that the points
   system and any later model is checked against.

The engine's memory is already an in-memory value with a narrow shape. `editor/types.py:35-48`
declares `History` with four fields; `services/curated_compose.py:553` fills two of them
(`featured`, `opened`) and returns at `:541-543` with `since = now - HISTORY_DAYS` where
`HISTORY_DAYS = 7` (`:72`). **`series_printed` and `source_cadence` are declared and never
filled**, so `signals.continuity` (`editor/signals.py:64-80`) and `signals.rarity` (`:82-96`)
return `0` for every item: two of the five selector signals are dead code rather than
unimplemented.

### What is stored today

Re-read at path:line for this ADR.

| the fact the memory needs | where it already lives | state |
|---|---|---|
| what printed, and which version | `edition_items` (`docs/schema.md:524-569`); `curated_compose.item_rows` writes one placement-less row per printed item (`services/curated_compose.py:303-341`) | present, immutable |
| the day and the number of an edition | `editions.local_date`, `editions.number` (`docs/schema.md:480-519`) | present, immutable |
| each feature's selector weight | `editions.composer_plan -> 'editorial' -> 'features' -> [].weight` (`contracts/editorial.py:81-87`, written at `services/curated_compose.py:262-283` and `repositories/editions.py:307,330`) | present, 1–3 kB per edition (ADR-0089 §1 item 3) |
| each desk's given minutes, lead and room reasons | `… -> 'desks' -> []` (`contracts/editorial.py:250-266`) | present |
| **each desk's `W_today`** | nowhere | **absent** |
| which page an item printed on | `edition_page_plans.page_plan -> 'pages' -> [] -> 'refs'` — "item id to the page number the edition prints for it" (`contracts/page_plan.py:239-241`; DDL `docs/schema.md:774-786`) | present; `edition_items.page` is **NULL** for a curated edition by design (`services/curated_compose.py:303-306`, ADR-0089 §5) |
| the episode count a page draws | a `marks` primitive's `marks_filled` / `marks_of` (`contracts/page_plan.py:167-170`, its rule at `:180-195`) | present |
| **the series an item belongs to, and its part** | derived in `facts/build.py:52` (`build_facts`) from the plugin payload; no column, no plan field | **absent** from the record |
| what the reader opened | `item_reads (user_id, edition_id, item_id, read_at)` (`docs/schema.md:788-795`), written by `ReadRepository.mark` (`repositories/reads.py:36-58`) | present, but see below |
| a source's name at print time | `editions.frozen_sources` (`services/edition_header.py:56-69`) | present |

**`item_reads` is empty in production.** The table and the routes exist
(`backend/app/api/v1/reads.py:44,58`), but no SvelteKit route proxies `/v1/editions/{id}/reads`
and nothing under `frontend/src` calls `mark_read`; the only reference outside the generated
client is `frontend/src/lib/api/generated/client.ts:1014-1043`. So §7.3's measure is a promise,
not a record, and any design that assumes it accrues is wrong until a writer ships.

`docs/curated-edition-design.md:446` says "what the reader opened — Present. The reader records
it." That is true of the API and false of the product.

### The constraint that shapes the answer

`docs/extension-seams.md` §2 item 6: *derived data goes in side tables keyed by item version,
never into `item_versions`*; and `docs/schema.md` §5: *prefer a new side table over a new column*.
Both point at a new table. The stronger rule sits above them: **an edition is a frozen,
append-only snapshot** (`docs/data-model.md` §8, `docs/schema.md:475-477`), and a new table beside
an edition is a second copy of a fact the edition already froze. So the design question is not
"which table" but "which facts are genuinely absent from the frozen record".

Two are: `W_today`, because it is a property of the *pool* the edition had and the pool is gone;
and an item's series link, because it is derived from a payload and never recorded.

## Decision

We will build the memory out of the immutable editions the paper already writes, and add exactly
two numbers-and-ids facts to the editorial plan. No new table. No migration.

### 1. The store: derive, and freeze two facts where they are decided

**Derived, with no new write:**

- printed items and their versions — `edition_items`;
- the day and number — `editions.local_date`, `editions.number`;
- each feature's weight, mode and reasons — `editions.composer_plan -> editorial -> features`;
- each desk's minutes, lead and room reasons — `… -> editorial -> desks`;
- each item's printed page — `edition_page_plans.page_plan -> pages[].refs`;
- the episode count a page draws — `… -> pages[].primitives[]` where `type == "marks"`, its
  `marks_filled` and `marks_of`;
- what the reader opened — `item_reads`.

**Frozen, because they are decided once and cannot be recovered later** (contracts are
`backend/app/curated/contracts/editorial.py`; the plan is 1–3 kB, and a feature adds ≲ 40 bytes):

| field | type | why it must be recorded |
|---|---|---|
| `DeskPlan.day_weight` | `int`, `ge=0` | `W_today`: the sum of the selector's weights for that desk's best few candidates. The pool is not stored, so it cannot be recomputed. It is the numerator of §14.4 step 3 and, averaged, its denominator. |
| `Feature.series`, `Feature.part` | `str \| None`, `int \| None` | The series an item belongs to and its part, as the editor already knows them from `ItemFacts`. Without them, "the paper printed part 6 on Tue" needs a payload-derived re-derivation in a repository — the rule this repository does not want twice. |

Both are derived values, so both are versioned by the plan's own `schema_version`. `SCHEMA_VERSION`
rises `"3"` → `"4"` and `type SchemaVersion = Literal["1", "2", "3"]` gains `"4"`
(`contracts/common.py:17-19`) — the ADR-0088 amendment 10 rule for a shape change — so
`composer_version` reads `curated/4`. Nothing else in the plan changes and no engine reads the fields
until phase 2 of the implementing task.

**Nothing new pins `item_versions`, so `RETENTION_REGISTRY` (`backend/app/core/retention.py:20-30`)
is not touched and no migration is written.** Two tables that already grow without a stated policy
get one, in the matrix at `docs/data-model.md:249-267`:

| table | policy |
|---|---|
| `item_reads` | keep while its edition exists; no prune. It is the measure §7.3 names, and it is ~1 row per item the reader opens. A row-count metric surfaces growth. |
| `edition_page_plans` | keep while its edition exists. It is the edition's own drawing, and its `refs` is the memory's page index. |

Editions are already kept forever and removed only by account deletion
(`docs/data-model.md` §8: "Deleting an account is an explicit job that removes editions before pool
rows").

### 2. The read interface: one pure value, one repository read

`EditionMemory` is the concept. Its implementation is the **existing** `History` value widened,
not a second type: `editor/types.py:35-48` already is "what earlier editions did, by id only", and
a rename buys nothing while touching every test that constructs one.

```python
# backend/app/curated/editor/types.py — a plain frozen dataclass: no database, no clock

@dataclass(frozen=True)
class Placed:
    """Where and when the paper printed an item. Ids and small numbers only."""
    day: date
    edition_number: int
    desk: str
    page: int | None            # None: an edition with no page plan (pre-curated)

@dataclass(frozen=True)
class Printed:                  # widened from `episode` + `date`
    episode: int
    date: date
    page: int | None = None
    edition_number: int | None = None

@dataclass(frozen=True)
class History:
    featured: Mapping[str, date] = field(default_factory=dict)          # unchanged
    opened: frozenset[str] = frozenset()                                # unchanged
    placed: Mapping[str, Placed] = field(default_factory=dict)          # new
    series_printed: Mapping[str, Printed] = field(default_factory=dict) # filled at last
    desk_weights: Mapping[str, tuple[int, ...]] = field(default_factory=dict)  # new, newest first
    source_cadence: Mapping[str, int] = field(default_factory=dict)     # unchanged, still unfilled
```

`desk_weights[desk]` is at most `DESK_EDITIONS = 14` integers, newest first. `W_usual` is their
mean, computed in the editor, not the repository: the repository returns what was stored and the
editor decides what it means — that is what keeps the editor pure and testable.

`features` must carry `day_weight` per desk in the *same* order as the window, so a test can state
"these three editions, these weights, this factor" without a clock.

`CuratedHistoryRepo.read` (`repositories/curated_history.py:38-62`) grows into the one read, and
keeps its two rules: every statement is scoped by `user_id` (through `BaseRepository`) and by
`profile_id`, and it never commits. It answers three windows, each named:

| window | value | why that bound |
|---|---|---|
| printed and placed | `PLACED_DAYS = 90` | a monthly series' previous part is 30 days back; 90 covers a quarterly one and stays cheap |
| day weights | `DESK_EDITIONS = 14` editions | §14.4 says 14 editions, not 14 days: a paper that composes twice in a day counts two |
| opened | `OPENED_DAYS = 365` | outcomes are the measure; a year is enough to check a model and small enough to read |

Two statements, both ids and small numbers, neither touching item text:

```sql
-- 1a. what printed, its weight, and its series link
SELECT e.number, e.local_date, f ->> 'item_id' AS item_id,
       (f ->> 'weight')::int AS weight, f ->> 'series' AS series, (f ->> 'part')::int AS part
FROM editions e
CROSS JOIN LATERAL jsonb_array_elements(e.composer_plan -> 'editorial' -> 'features') AS f
WHERE e.user_id = :user_id AND e.profile_id = :profile_id
  AND e.composer_version LIKE 'curated/%' AND e.local_date >= :placed_since

-- 1b. each reading desk's day weight and given minutes, the last 14 editions
SELECT e.number, d ->> 'desk_id' AS desk_id, (d ->> 'day_weight')::int AS day_weight,
       (d ->> 'given_minutes')::numeric AS given_minutes
FROM editions e
CROSS JOIN LATERAL jsonb_array_elements(e.composer_plan -> 'editorial' -> 'desks') AS d
WHERE e.user_id = :user_id AND e.profile_id = :profile_id
  AND e.composer_version LIKE 'curated/%' AND d ? 'day_weight'
ORDER BY e.number DESC LIMIT :desk_editions * 6
```

```sql
-- 2. the printed page, from the plan the reader draws. Only for editions that hold
--    a predecessor: at most MAX_PAGE_READS = 8 editions per compose.
SELECT e.id, kv.key AS item_id, (kv.value)::int AS page
FROM editions e
JOIN edition_page_plans p
  ON p.edition_id = e.id AND p.user_id = e.user_id AND p.frame_id = :lead_frame
CROSS JOIN LATERAL jsonb_array_elements(p.page_plan -> 'pages') AS pg
CROSS JOIN LATERAL jsonb_each_text(pg -> 'refs') AS kv
WHERE e.user_id = :user_id AND e.id = ANY(:edition_ids)
```

Reading every page plan in a 90-day window would be up to ~12 MB; reading the ones that hold a
predecessor is ~0.1 MB. `MAX_PAGE_READS` bounds it, and a compose that hits the bound states
`page: None` rather than inventing one.

The service (`services/curated_compose.py:520-568`) does the only impure work: it reads the
windows, resolves each edition's lead frame, and constructs `History(...)`. The editor keeps its
signature: a pool, the reader's choices, and a history in; one `EditorialPlan` out.

### 3. Each consumer

**(a) The day factor.** `editor/desk_plan.py:76-79` stops pinning. A new pure function in
`editor/ledger.py`, beside the clamp it already has:

```python
def day_factors(*, today: Mapping[str, int], usual: Mapping[str, tuple[int, ...]]) -> dict[str, float]:
    """§14.4 step 3: clamp(W_today / W_usual, 0.5, 2). 1.0 for a desk with no history."""
```

A desk with fewer than `DAY_FACTOR_MIN = 14` stored editions, or with `W_usual == 0`, gets `1.0` —
today's behaviour exactly, so the change is invisible until the history exists. The desk's room
reasons do not change: `room.usual`, `room.lead`, `room.heavy_day`, `room.quiet_day`, `room.empty`
(`editor/desk_plan.py:300-330`, `contracts/editorial.py:250-266`) are the words the contents page
prints and the reader already sees. **The factor's numbers ride the existing reasons' `params`
(`factor_bp`, `weight_today`, `weight_usual`, `editions`), so one fact keeps one code.**

> The brief named a code `room.day_factor`. We deliberately do not add it. A new code is a new
> sentence in `styles/magazine/words.json:76-101` and a new row in `ROOM_WHY`
> (`flow/furniture/desk_contents.py:55-62`) for a fact the reader-visible page already states as
> "a heavy day" or "a quiet day", and the day the factor is near 1 the paper would print a reason
> for nothing. The number is needed by the *model*, not by the page, so it is recorded as data
> (`DeskPlan.day_weight`) and carried in the reasons that already fire.

**(b) "Previously" and "Update".** A new pure module, one responsibility:

```python
# backend/app/curated/editor/memory.py — what the paper printed before, said beside an item
def annotate(item: ItemFacts, edition: Edition) -> Reason | None:
    """`memory.update` for a story the paper already ran, else `memory.previously` for an
    earlier part of a series, else None. No history, no sentence."""
```

It is called where `Feature.reasons` is built (`editor/plan.py`), so the reason is stored with the
feature (`services/curated_compose.py:303,382-385`) and reaches the page by the path every other
reason takes. Both codes are `kind="signal"` — they are facts about the paper's own record, and
they already have a `control` slot for "the setting that would change this" (none, for a fact).

| code | when | params | the style prints |
|---|---|---|---|
| `memory.update` | the item's id printed in an earlier edition | `prev_date`, `prev_page`, `prev_number`, `prints` | "Update · this ran on Tuesday 4 November, p. 4." |
| `memory.previously` | the item's `series` printed with a lower `part` | `part`, `of`, `prev_part`, `prev_date`, `prev_page`, `prev_number` | "Part 7 of 12 · the paper printed part 6 on Tuesday 4 November, p. 4." |

`prev_page` is `None` when the earlier edition has no page plan; the style has a variant that
states the date alone. **No word is invented**: every value comes from the stored record, which is
why the series link and the page must be frozen rather than guessed. Two sentences join
`words.json:76-101`; the `Code` pattern (`contracts/common.py:51`) already permits `memory.update`.

**Not in this ADR: a cross-day *story* follow-up** — a different item about the same event days
later. The phase-1 study measured the 72 h matcher at 1 of 13 follow-ups 79–205 h apart
(`evidence/r11-stories/phase1-handoff.md`). Fixing that is a content decision inside
`editor/stories.py` (a wider candidate window, and the earlier items' facts beside the pool), not a
memory decision: the record above already holds every id it would need. It needs its own ADR and
its own recall measurement.

**(c) Outcomes.** The record is `item_reads`, and the memory reads it as `History.opened` exactly
as today. Two additions, both small:

- **A writer.** The reader view marks an item when the article opens from the paper, through one
  new SvelteKit route `/api/editions/[id]/reads` that proxies the existing, idempotent
  `POST /v1/editions/{id}/reads` (`api/v1/reads.py:58`, `repositories/reads.py:36-58`). Nothing
  new is stored and no repository changes.
- **An evaluation read.** A dev-only script (`backend/app/curated/dev/outcomes.py`) joins
  `item_reads` to `composer_plan -> editorial -> features` and answers "for the last N editions,
  which features the reader opened, with their desk and weight". That is the measure §7.3 names,
  and it is evidence tooling, not product code: it starts no route, writes no file, and holds no
  state.

A later learned ranker reads the same `History` value through the §7.3 seam. Nothing in the engine
changes to accept it: the selector's output is still one weight and its reasons per item.

### 4. The reader's control (§9 item 5)

**Recommendation: the reader can see counts and clear the outcome record; the reader is told in
one sentence that past editions are the paper's own record and go with the paper.**

A fifth row in the paper-settings panel (`frontend/src/routes/papers/settings`), headed
**Memory**, states two counts and nothing else:

> This paper remembers 41 stories from its last 14 editions. You opened 6 of them. **[Forget what
> I opened]**

- The counts are computed, not stored: `count(placed)`, `count(opened)`.
- The button deletes the reader's `item_reads` rows for this user. It cannot delete the printed
  record, and the panel says why in one sentence: the paper's own back numbers are the paper, so
  they go with it. There is no separate "memory store" to clear, which is the honest consequence
  of deriving instead of copying.
- It does not clear the day factor. The factor is a property of the paper's own past editions, not
  of the reader's behaviour, and a reader who clears their opens has not asked the paper to forget
  what it printed.
- The panel is Advanced, not a top-level choice: a reader who never opens it still gets a good
  paper (AGENTS.md, Configurability).

### 5. Privacy, and the no-logging invariant

- The store is **ids and numbers**: `user_id`, `profile_id`, `edition_id`, `item_id`, `series` (a
  name the source prints, and a favourite already names it), `edition_number`, `local_date`,
  `page`, `desk`, `weight`. **No title, deck, body, picture or URL is stored by this design**, and
  the two new plan fields are one string and two integers.
- Every read is scoped by `user_id` and `profile_id`. Another reader's edition has no row, so the
  answer is 404 by construction, not 403 (`AGENTS.md`, Repo scoping).
- **Nothing logs an id list or an item.** The compose's existing logging rules apply unchanged;
  the new repository is a read and logs nothing. The dev outcome script prints counts and item
  ids only, and only to a terminal.
- The one place content is present is the compose itself: it already reads the pool's payloads
  through `build_facts` (`facts/build.py:52`). This design adds **no new content read**: the series
  link and the page are frozen at compose time instead of re-derived at read time, which strictly
  reduces the content the memory path touches.
- Deleting the account already deletes editions, then pool rows (`docs/data-model.md` §8). It
  deletes `item_reads` with them.

### 6. Rollout: history accrues from day one, consumers switch on at a threshold

| phase | ships | the memory is useful when | reader-visible change |
|---|---|---|---|
| 1. Store | `SCHEMA_VERSION` 4; `DeskPlan.day_weight`; `Feature.series`/`part`; two retention-matrix rows | first new edition | none |
| 2. Interface | `History` widened; the one repository read; the service fills it | immediately for `placed` and `opened`; series links only for editions composed at version 4 | none |
| 3. Day factor | `day_factors`; `desk_plan` reads it | **14 editions** with a stored `day_weight` (`DAY_FACTOR_MIN`); before that factor 1.0 | a heavy day grows a desk's minutes, which the contents page already states |
| 4. Previously / Update | `editor/memory.py`; two sentences | immediately for `memory.update` (any stored edition); series links need one version-4 edition printed earlier | "Update · …" and "Part 7 of 12 · …" beside a feature |
| 5. Outcomes | the reader's writer; the Memory panel; the dev outcome read | the day the writer ships (~30 editions for a stable measure) | the article view records an open; one settings row |

History accrues from the day phase 1 lands, so phase 3 waits ~14 days of real composing, not 14
days of work. Every consumer has a defined "no history" answer, and it is today's behaviour, so no
phase ever changes an edition the reader already has. Editions composed before phase 1 keep
`page: None` — the style's variant sentence covers them, and no backfill is invented.

### 7. Every seam, and its tier

| path | seam | tier |
|---|---|---|
| `backend/app/curated/contracts/editorial.py` (`Feature.series`/`part`, `DeskPlan.day_weight`), `contracts/common.py` (`SCHEMA_VERSION`) | the curated engine's contracts (ADR-0088) | **gated** — this ADR |
| `backend/app/curated/editor/{types,memory,desk_plan,ledger,plan}.py` | the curated engine | **gated** — this ADR |
| `backend/app/curated/styles/magazine/words.json` (two `reason_text` sentences) | the paper's words | **gated** — this ADR |
| `backend/app/repositories/curated_history.py` | schema and scoping | **gated** — this ADR |
| `backend/app/services/curated_compose.py` | no doc trigger; `seam_warn` off | review only |
| `backend/app/api/v1/reads.py` (unchanged route, one new proxy), `frontend/src/routes/api/editions/[id]/reads/+server.ts`, the Memory settings row | API and auth | **auto** for the API (CI regenerates the client) + **gated** for `docs/auth-and-api.md` if the route's contract changes — it does not |
| `docs/schema.md` (the plan's two new fields, no DDL change), `docs/data-model.md` (two retention rows) | the schema's and the retention's source of truth | **gated** (a `docs/` change) |
| `docs/composition.md` §5 (reason codes) | the reason appendix | **gated** — this ADR records the two codes |
| `backend/app/core/retention.py` | the retention registry | **not touched**: nothing new pins `item_versions` |
| `backend/migrations/` | schema | **not touched**: no table, no column |
| `backend/app/features/`, `backend/app/decision/` | the §12 decision-model seam | **not touched**. A later model reads `EditionMemory` through §7.3's existing narrow output. Nothing here is `spec` tier, so this ADR needs no human review *for the seam* — it needs one because it changes a contract. |

## Consequences

### Positive

- **No new table, no migration, no second copy of a fact.** The memory is the paper's own back
  numbers, so it cannot disagree with them. A bug in the read is a fixed query, not a backfill.
- The two facts that were genuinely absent (a desk's day weight, an item's series link) are frozen
  in the plan that already freezes `given_minutes` and `usual_minutes` — the same kind of value, in
  the same place, versioned the same way.
- The editor stays pure and its signature does not change. Every consumer is a pure function over
  one frozen value, so each gets a falsifier that constructs three editions by hand.
- Two dead signals get their input: `series_printed` is filled, so `signals.continuity`
  (`editor/signals.py:64-80`) can fire at last.
- §7.3's measure becomes real, and a later model needs no engine change.

### Negative

- **The memory is bounded by what the plan stores.** A future consumer that needs a fact the plan
  did not freeze (say, a per-source day weight) pays the same price: one field, one version bump.
- The read is two statements over an unbounded history; `PLACED_DAYS` and `MAX_PAGE_READS` are
  what keep it cheap, and a paper with 500 editions is not faster than one with 30.
- A series link is frozen at compose time, so a plugin that re-labels a series after print does not
  update the record. That is the price of an immutable edition, and it is the right price.
- `page: None` for pre-curated editions means one style variant that a reader may see once.

### Neutral

- `item_reads` becomes load-bearing. Until phase 5 its emptiness is invisible; after it, a broken
  writer is a silent loss of the measure, so phase 5 ships with a counted test and a row-count
  metric.
- `test_curated_page_plans_repo.py:150-160` already builds `CuratedHistoryRepo` for two users; the
  widened read keeps that shape and gains falsifiers for each window.

## Alternatives considered

- **A memory side table (`edition_memory`, `desk_weights`, `series_prints`).** Rejected: it copies
  what `editions`, `edition_items` and `edition_page_plans` already hold, in a second place that
  can drift, and it must be written in the compose transaction anyway — so it buys nothing but a
  migration, a retention row, a backfill and a consistency invariant.
- **Derive `W_today` by re-running the selector.** Rejected: the pool is not stored, so the
  selector cannot be re-run over a past day.
- **Derive the series link in the repository from `item_versions.payload`.** Rejected: the series
  rule is a plugin-aware adapter (`facts/adapters`, `facts/build.py:52`), so SQL would be a second
  derivation of the same fact — the exact duplication `AGENTS.md` rule 4 forbids.
- **Store `page` in `edition_items.page`.** Rejected: ADR-0089 §5 says a curated row without a
  page is not a placement, and the page plan is the drawing's source of truth. Writing a page
  there would be a second, competing answer to "which page".
- **Read every page plan in the window.** Rejected: up to ~12 MB per compose for a number that a
  handful of editions hold.
- **A `room.day_factor` code.** Rejected in §3(a): a new code, a new sentence and a new `ROOM_WHY`
  row for a fact the page already states, and a reason printed for a factor near 1.
- **A `memory` reason *kind*.** Rejected: `kind` names a family the style and the UI render
  differently (`contracts/common.py:44`). These two codes are `signal` facts and print like the
  other signals; a new kind would touch the `Literal`, the UI's control mapping and every reason
  test to say nothing new.
- **Clear everything, including past editions** (§4). Rejected: it would break
  `UNIQUE (profile_id, number)` and renumber the paper; deleting the paper already does this
  honestly.
- **Infer opens from scroll depth.** Rejected for now: a new store, a new privacy story, and a
  weaker signal than the article view.

## References

- `docs/curated-edition-design.md` §2 signal 5 (:48), §7.2 (:352), §7.3 (:375-391), §9 item 5
  (:419), §11 (:435-446), §12.7 (:574-583), §14.4 (:752-784)
- `docs/adr/0088-amendment-10-the-edited-paper.md` §4 (stories)
- `docs/adr/0089-a-curated-edition-stores-its-page-plans.md` (§5: a row without a page is not a
  placement)
- `docs/data-model.md` §8 (retention, the append-only matrix at :249-267)
- `docs/schema.md` §3.4 (`editions`, `edition_items`), §3.5 (`edition_page_plans`, `item_reads`),
  §5 (extension rules)
- `docs/extension-seams.md` §2 items 4–6 (the retention registry, the side-table rule, derived
  value versions)
- `harness-local/agent-workflow/evidence/r11-stories/phase1-handoff.md` (the 72 h matcher's recall
  on follow-ups 79–205 h apart)
- Code re-read for this ADR: `repositories/curated_history.py:28-62`, `repositories/reads.py:36-58`,
  `repositories/page_plans.py:43-76`, `services/curated_compose.py:72,262-283,303-341,520-568`,
  `services/edition_header.py:56-69`, `curated/editor/types.py:27-48`,
  `curated/editor/signals.py:64-96`, `curated/editor/desk_plan.py:50,76-79,300-330`,
  `curated/editor/ledger.py:62-79`, `curated/contracts/editorial.py:81-87,250-266`,
  `curated/contracts/common.py:19-21,44-55`, `curated/contracts/page_plan.py:127,167-195,226-267`,
  `core/retention.py:20-30`, `frontend/src/lib/api/generated/client.ts:1014-1043`
