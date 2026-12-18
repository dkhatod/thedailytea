# ADR-0096 amendment 1: what the memory counts

**TL;DR:** the owner's 23 November 2026 answers on what the reading memory counts: the exact
signal definitions (§2), storage and `item_reads` (§3), the read API (§4), the editor's control
(§5), reason codes (§6) and the retirement state machine (§7).

- **Status:** accepted (owner, 23 November 2026, with the answers below); the owner merges each phase with its code
- **Date:** 2026-11-23
- **Deciders:** the owner (ADR-0088 amendment 10 §6e, binding); drafted by `MemoryPlan`
- **Amends:** ADR-0096 §1 (the store), §2 (the read interface), §3 (the consumers), §4 (the
  reader's control), §5 (privacy)
- **Related:** ADR-0088 amendment 10 §6e (the binding owner spec), ADR-0096 (accepted),
  `docs/data-model.md` §8 (retention), `docs/schema.md` §3.5 (`item_reads`),
  `docs/extension-seams.md` §2 items 4 and 6, `docs/auth-and-api.md` §4–§5,
  `harness-local/inbox/arch.md` §6A, `TASK-DK0464`

## 1. Context

ADR-0096 counts one reader act: **an open**. It states the record (`item_reads`), the read
(`History.opened`), one settings row and one control, and it deliberately rejects scroll depth
("Infer opens from scroll depth. Rejected for now: a new store, a new privacy story, and a weaker
signal than the article view", ADR-0096 §Alternatives).

The owner replaced that decision on 23 November 2026 (ADR-0088 amendment 10 §6e):

- the reader view records **how far** the reader read — the deepest point reached as a share of the
  piece's length, per user;
- **a finish is that share at 90% or more**, and a finish is derived, not a separate act;
- a **dismiss** retires a piece;
- a piece whose **page the reader saw but did not open** gets one more chance in a later edition,
  and a second unopened pass retires it;
- **open and leave within about ten seconds is a pass**; **never shown is not a pass**;
- every effect prints a structured reason; depth is **visible** and **clearable**;
- no hidden learned weight ever reads depth.

That is four new facts, one new act and three new retirement rules. It is one amendment because the
facts share one record, one write path and one read.

### What exists at `HEAD 9b3c889e`

Re-read at path:line for this amendment.

| thing the spec needs | state today |
|---|---|
| an open recorded from the paper | **built.** `ReaderState.recordOpen` (`frontend/src/lib/reader/state.svelte.ts:625-630`) → `markRead` (`frontend/src/lib/api/reads.ts:14-27`) → `POST /api/editions/[id]/reads` → `POST /v1/editions/{id}/reads` (`backend/app/api/v1/reads.py:58-72`) → `ReadRepository.mark` (`backend/app/repositories/reads.py::record`) |
| the record | `item_reads (user_id, edition_id, item_id, read_at)` (`backend/migrations/versions/20261022_0900_0010_item_reads.py:29-52`); primary key `(user_id, edition_id, item_id)`, keys to `users`, `editions`, `items`, all `ON DELETE CASCADE` |
| how far the reader read | **absent.** No depth column, no measurement, no emitter |
| a dismiss | **absent.** No control, no column, no route (`grep -rn dismiss frontend/src` finds only unrelated popovers) |
| a page seen but not opened | **partly free.** The paper is a spread book: the reader already holds which pages are on screen (`frontend/src/lib/reader/readerModel.ts:59-79` `spreadPages`/`spreadKeys`), and the page plan already states which items a page holds (`backend/app/curated/contracts/page_plan.py:255` `refs`, read in the browser by `frontend/src/lib/curated/reader.ts:37-40` `planPageOf`). Nothing writes it |
| a memory the editor can read | **absent.** `History` has four fields (`backend/app/curated/editor/types.py:36-48`); `curated_compose` fills two (`backend/app/services/curated_compose.py:553`) |
| series continuity | **declared, gated wrong.** `signals.continuity` (`backend/app/curated/editor/signals.py:66-80`) fires only when the reader **marked the series as a favourite** (`:71`), and needs `History.series_printed`, which nothing fills |
| a colophon | **absent.** No colophon furniture, no Tomorrow line (`grep -rn colophon backend/app` finds nothing) |

Two premises in the brief are stale and the plan corrects them:

1. **The writer exists.** ADR-0096 phase 5 shipped (`TASK-DK0464` Progress, 23 Nov): the proxy, the
   browser door, the dev outcome read and the Playwright case are in the tree. Depth extends a
   record that already accrues; it does not create one.
2. **ADR-0096 phases 1–2 have not landed.** `SCHEMA_VERSION = "3"`
   (`backend/app/curated/contracts/common.py:17`), so the single 3 → 4 bump that ADR-0096 §1 claims
   is still available. This amendment rides it. Nothing here writes a second bump.

### The constraint that shapes the answer

ADR-0096's conclusion holds: **derived data goes in side tables keyed by item version, never into
`item_versions`** (`docs/extension-seams.md` §2 item 6), and **an edition is a frozen, append-only
snapshot** (`docs/data-model.md` §8). Depth and passes are not facts about the edition. They are
facts about **one reader's act on one printed piece of one edition**, which is exactly what
`item_reads` already keys. So the store is not a new table and it is not the plan: it is the row
that already exists, widened.


## Answers (23 November 2026)

- **Q1 Dismiss** (owner): the reader gets a quiet **"Not this one"** control in the reader view and
  on long-press or hover in the paper. It sets `dismissed_at`, retires the piece and prints
  `reader_dismissed`.
- **Q2 Forget** (owner, with the control's description): "Forget what I opened" clears reads, depth
  and passes; dismissals survive, so a refused piece stays retired.
- **Q3 `PAGE_DWELL_MS`** (manager): **3000 ms**. The owner asked the paper not to assume; a
  conservative dwell lets a weak piece print once more rather than retire a skim.

## 2. Signals: exact definitions

A **signal** is one reader act on one piece of one edition. Every signal names what it means, who
emits it, what it writes, and why a repeat write changes nothing. Numbers are fixed constants in
`backend/app/curated/editor/constants.py` and `frontend/src/lib/reader/memory.ts`; none of them is a
setting, because none of them changes a perceivable outcome the reader can explain in one sentence.

| signal | exact definition | emitter | writes | idempotent because |
|---|---|---|---|---|
| **open** | The reader opens the item's full article from the paper. An open from search, from the Library, or from a reader with no edition id is not an open from the paper. | `ReaderState.recordOpen` (`state.svelte.ts:625`), which already refuses a reader with no `editionId` | `read_at = now()` | the column is first-write (`COALESCE(item_reads.read_at, EXCLUDED.read_at)`), and `recordedReads` sends one call per item per visit |
| **depth** | The deepest point reached in the article overlay, as a share of the piece's scrollable length, in basis points: `depth_bp = round(10000 × (scrollTop + clientHeight) / max(1, scrollHeight))`, clamped to 0…10000. Take the maximum over the visit. | `.article-surface`'s scroll handler (`frontend/src/lib/reader/ArticleReader.svelte:487-497`, one scroll container for A4 and phone — `:645-660` `overflow-y: auto`) through one pure function `depthBp()` | `depth_bp = GREATEST(item_reads.depth_bp, EXCLUDED.depth_bp)` | the column is monotonic, so a repeat, a retry or an out-of-order write cannot lower it |
| **sampling bound** | The browser sends depth only when the **decile** rises (`DEPTH_STEP_BP = 1000`), plus once when the article closes. At most `10 + 1` writes per piece per visit. | `frontend/src/lib/reader/memory.ts` `nextDepthStep()` | one `PUT` | the decile is a function of the last sent value, held in memory for the visit |
| **quick leave** | The reader leaves the article within `QUICK_LEAVE_MS = 10000` of opening it. It is a **pass**, even when depth reached 100%. | `ReaderState.closeArticle` (`state.svelte.ts:632`) | `passed_at = now()` | first-write (`COALESCE`) |
| **page seen** | The spread or page that carries the item's page stayed on screen for `PAGE_DWELL_MS = 1500` continuously during one visit, and the reader did not open the item in that visit. The paper is paged, so "on screen" is a value the reader already computes: `spreadKeys(geom, view.gi)` (`readerModel.ts:74-79`) returns the keys the current group shows — two keys on the A4 spread, **one on the phone**, where `narrow` makes a one-page book (`:61`) — and each key is `P<n>` (`frontend/src/lib/curated/reader.ts:20-27`), whose plan page carries `refs` as **item id → page number** (`contracts/page_plan.py:255`), so the items of page `P` are `Object.entries(page.refs).filter(([, n]) => n === page.n)`. A page that was printed but never displayed is **not** a pass, and a legacy edition, which has no page plan, records no pass at all. | `frontend/src/lib/reader/memory.ts` `seenItemIds()`, driven by a `$effect` on the reader's group | `seen_at = now()` | `ON CONFLICT DO NOTHING`: the first unopened display of that edition is the fact |
| **dismiss** | The reader states that the piece is not for them ("Not this one"). It is a separate act from an unopened page: a pass is the paper's inference, a dismiss is the reader's word. | a control on the item in the paper and in the article overlay | `dismissed_at = now()` | first-write (`COALESCE`) |
| **finish** | **Derived, never written:** `depth_bp >= FINISH_BP = 9000` on a row whose `passed_at IS NULL`. A quick leave overrides a depth of 100% for that row, because the owner's ten-second rule says the reader did not read it. | nobody; it is a predicate | nothing | it is a function of stored columns |
| **forget** | "Forget what I opened": clear `read_at`, `passed_at` and `depth_bp` for this user, then drop rows left with no fact. Passes (`seen_at`) and dismissals (`dismissed_at`) survive. | the Memory panel's button | `read_at = NULL, passed_at = NULL, depth_bp = 0` | the statement is absolute, not relative to a prior value |

**Never log an item.** No signal prints an id list, a title or a body. The only logging in the path is
the API's existing request logging, which states a route and a status.

**One row, many acts.** The five signals that write an act (open, depth, quick leave, page seen,
dismiss) write the same row, keyed `(user_id, edition_id, item_id)`, so "what the reader did with
this piece of this paper" is one row and never a join across stores. `finish` and `forget` write
nothing: one is a predicate, the other clears columns.

## 3. Storage

### 3.1 Widen `item_reads`; do not add a table

`item_reads` is already the right key (one reader, one edition, one item), already user-scoped,
already deleted with the edition, already outside the retention registry because it pins
`item_versions` nowhere
(`backend/migrations/versions/20261022_0900_0010_item_reads.py:1-8`). Four facts join one row.

A new table would copy the key, need its own cascade, its own scoping test and its own join for
every question the editor asks. It would also make "did the reader open it, and how far did they
get" a two-store question. That is the duplication `AGENTS.md` rule 4 forbids.

### 3.2 The DDL

Migration `000000000030` (`backend/migrations/versions/`), one table, no data moved:

```sql
-- An open is no longer the only act that writes a row: a page seen unopened writes one too,
-- so the row's time is the open's time and it is NULL when the reader never opened the piece.
ALTER TABLE item_reads
    ALTER COLUMN read_at DROP DEFAULT,
    ALTER COLUMN read_at DROP NOT NULL,
    ADD COLUMN seen_at      TIMESTAMPTZ NULL,
    ADD COLUMN passed_at    TIMESTAMPTZ NULL,
    ADD COLUMN depth_bp     SMALLINT NOT NULL DEFAULT 0,
    ADD COLUMN dismissed_at TIMESTAMPTZ NULL;

-- No row without an act, and no depth without an open. Both are the invariants the repository
-- would otherwise have to trust.
ALTER TABLE item_reads
    ADD CONSTRAINT item_reads_act_check    CHECK (read_at IS NOT NULL OR seen_at IS NOT NULL
                                                  OR passed_at IS NOT NULL
                                                  OR dismissed_at IS NOT NULL),
    ADD CONSTRAINT item_reads_depth_check  CHECK (depth_bp BETWEEN 0 AND 10000),
    ADD CONSTRAINT item_reads_depth_open   CHECK (depth_bp = 0 OR read_at IS NOT NULL);

-- The editor's one read walks items, not editions.
CREATE INDEX item_reads_item_idx ON item_reads (user_id, item_id);
```

`read_at` keeps its name and its meaning (**the reader opened this piece of this edition**); it only
becomes nullable, because a page seen unopened now writes a row. Existing readers of `read_at`
(`ReadRepository.list_for_edition`, `backend/app/repositories/read_state.py::list_for_edition`) must add
`WHERE read_at IS NOT NULL`, or a pass would show as an open. That one line, and its test, is the
whole cost of the widening to existing code.

### 3.3 User scoping

Every statement takes `user_id`, through `BaseRepository._user_id`, exactly as `item_reads` does
today. The editor's read takes `(user_id, profile_id)`: `item_reads` carries no `profile_id`, so the
read joins the edition and asks the edition for its paper:

```sql
SELECT ir.item_id, ir.edition_id, e.number, e.local_date,
       ir.read_at, ir.seen_at, ir.passed_at, ir.depth_bp, ir.dismissed_at
FROM item_reads ir
JOIN editions e ON e.id = ir.edition_id AND e.user_id = ir.user_id
WHERE ir.user_id = :user_id AND e.profile_id = :profile_id
  AND e.local_date >= :since
```

A reader with two papers keeps two memories. Another reader's row cannot appear: the join states
the same `user_id` on both sides. A request for another reader's edition answers 404 by the
repository's existing `INSERT … SELECT FROM edition_items` shape (`repositories/reads.py::record`), not 403.

### 3.4 Retention

One row in the matrix at `docs/data-model.md` §8. ADR-0096 §1 agreed to add it; the matrix does
not carry it yet, so phase 1 adds it:

| table | policy |
|---|---|
| `item_reads` | keep while its edition exists; no prune. A row is one piece of one edition the reader touched: at a dozen interactions a day it is ~4k rows a year, and depth adds 2 bytes to each. A row-count metric surfaces growth before it matters. Account deletion removes it with the edition. |

Nothing new pins `item_versions`, so `RETENTION_REGISTRY` (`backend/app/core/retention.py`) is not
touched.

### 3.5 The write-rate bound

The bound is the client's, and the server needs no limiter:

- depth is sent on a rising decile only, so one piece costs at most eleven writes in a visit;
- the open, the quick leave, the pass and the dismiss are one write each, on one row;
- every write is monotonic (first-write or `GREATEST`), so a duplicate is a no-op and the server has
  no counter to keep.

A tablet that fires one scroll event per frame would send eleven `PUT`s, not eleven hundred. If a
later client breaks that rule the server still answers in one statement on one row; the falsifier
(`test_depth_is_sent_once_per_decile`) is what keeps it true. A reader who closes and reopens the same
piece re-sends its deciles from zero; the write is monotonic, so that costs statements and never
changes a stored fact.

## 4. The API

FastAPI stays internal: the browser talks only to SvelteKit (`docs/auth-and-api.md` §5). One new
`PUT` carries every signal, because every signal is one idempotent merge into one row. Four routes
per act would be four proxies, four client functions and four repository methods for one statement.

### 4.1 FastAPI

| method and path | body | effect | answer |
|---|---|---|---|
| `PUT /v1/editions/{edition_id}/reads/{item_id}` **(new)** | `{opened?: bool, seen?: bool, passed?: bool, depth_bp?: int, dismissed?: bool}` — at least one field | one statement, `backend/app/repositories/reads.py` `record` | 204; 404 when the item is not on that reader's edition |
| `POST /v1/editions/{edition_id}/reads` **(existing, unchanged)** | `{item_id}` | `record(opened=True)` | 204; 404 as today |
| `DELETE /v1/editions/{edition_id}/reads/{item_id}` **(existing, unchanged)** | — | delete the row | 204; 404 as today |
| `DELETE /v1/reads` **(new)** | — | forget what I opened (the **forget** row in §2: three columns cleared, empty rows dropped) | 204, idempotent |
| `GET /v1/reads/summary` **(new)** | — | the Memory panel's counts and up to `PANEL_ROWS = 20` rows, ids and numbers only | `200` `ReadSummaryPayload` |

The `PUT` is one statement, and every column move is monotonic:

```sql
INSERT INTO item_reads (user_id, edition_id, item_id, read_at, seen_at, passed_at, depth_bp,
                        dismissed_at)
SELECT :user_id, ei.edition_id, v.item_id,
       CASE WHEN :opened    THEN now() END,
       CASE WHEN :seen      THEN now() END,
       CASE WHEN :passed    THEN now() END,
       CASE WHEN :opened THEN :depth_bp ELSE 0 END,
       CASE WHEN :dismissed THEN now() END
FROM edition_items ei
JOIN item_versions v ON v.id = ei.item_version_id
WHERE ei.edition_id = :edition_id AND v.item_id = :item_id AND ei.user_id = :user_id
ON CONFLICT (user_id, edition_id, item_id) DO UPDATE SET
    read_at      = COALESCE(item_reads.read_at, EXCLUDED.read_at),
    seen_at      = COALESCE(item_reads.seen_at, EXCLUDED.seen_at),
    passed_at    = COALESCE(item_reads.passed_at, EXCLUDED.passed_at),
    depth_bp     = GREATEST(item_reads.depth_bp, EXCLUDED.depth_bp),
    dismissed_at = COALESCE(item_reads.dismissed_at, EXCLUDED.dismissed_at)
```

The `SELECT … FROM edition_items` is the check, not a check beside the write: an item that is not on
the reader's edition inserts nothing, so the route answers 404 without a race. `POST …/reads`
becomes a thin call to the same repository method, so there is one write path and the shipped tests
and the Playwright case keep passing unchanged.

A body that states `depth_bp` is accepted only when that row has an open (the
`item_reads_depth_open` constraint). A depth write that arrives before its open is dropped by the
statement rather than raised as an error, and the client re-sends the current depth when the article
closes. A reading measure never breaks a reading.

### 4.2 SvelteKit

| route file | method | forwards to |
|---|---|---|
| `frontend/src/routes/api/editions/[id]/reads/[itemId]/+server.ts` (exists, `DELETE`) | add `PUT` | `PUT /v1/editions/{id}/reads/{itemId}`, body passed through with its five optional booleans and integer validated as a 0…10000 integer |
| `frontend/src/routes/api/reads/+server.ts` (new) | `DELETE` | `DELETE /v1/reads` |
| `frontend/src/routes/api/reads/summary/+server.ts` (new) | `GET` | `GET /v1/reads/summary` |

Each uses `contentProxy` like the shipped one (`frontend/src/routes/api/editions/[id]/reads/+server.ts`):
the session is forwarded, another reader's edition is the API's 404, and no route invents a status.
The browser door is two functions in `frontend/src/lib/api/reads.ts`: `recordRead(editionId, itemId,
act)` and `forgetOpens()`. `markRead` becomes `recordRead(id, item, {opened: true})`, so the existing
unit test and the e2e keep proving the same behaviour.

## 5. The editor's input

### 5.1 One typed value, the `favourites` pattern

`Memory` is a new contract in `backend/app/curated/contracts/editorial.py`, held by `Inputs` beside
`Favourites` (arch.md §6A's recommendation, and the shape the plan already uses for a per-reader
fact):

```python
class ReadPart(CuratedModel):
    """The last part of a series the reader finished, and the day the paper printed it."""

    part: int = Field(ge=0)  # Feature.part, from ItemFacts.episode
    day: date


class Memory(CuratedModel):
    """What this reader did with the paper, by id only. No content, ever (design §7.3).

    Only the items and series of *today's pool* appear: the value is what the editor used, so it
    is the size of the pool's decisions and not of the reader's history. A fact the paper does not
    have is absent; it never guesses one (design §3).
    """

    opened: frozenset[str] = frozenset()  # opened, not finished
    finished: frozenset[str] = frozenset()  # depth_bp >= FINISH_BP, not passed
    passed: dict[str, int] = Field(default_factory=dict)  # item id -> unopened passes
    dismissed: frozenset[str] = frozenset()
    series_read: dict[str, ReadPart] = Field(default_factory=dict)  # series id -> last part
```

`Edition.memory: Memory` is new (`backend/app/curated/editor/types.py`, beside `favourites`), and
`Inputs.memory: Memory` records it in the plan, so an edition states what its editor was told and a
re-cut stays possible. Both fields default, so a plan composed before this amendment still validates.

**Amendment to ADR-0096 §2:** `History.opened` moves to `Memory.opened`. ADR-0096 put the reader's
opens on the paper's history; this amendment splits the two values by the question they answer —
`History` is **what the paper printed** (`featured`, `series_printed`, `placed`, `desk_weights`,
`source_cadence`), `Memory` is **what the reader did** (opened, finished, passed, dismissed, series
read). One fact keeps one home (rule 4). The move is free: ADR-0096 phase 2 has not landed
(`contracts/common.py:17`), and the two consumers are `select.eligible`
(`editor/select.py:66-70`) and `probes/outcomes.py`.

### 5.2 Where the editor reads it

**a. Retirement — `editor/select.py` `eligible()` (:56-70), one place.** The function already states
the carry-over rule in the memory's terms. It gains three clauses and loses one:

```python
if item.item_id in memory.finished or item.item_id in memory.dismissed:
    return False
if memory.passed.get(item.item_id, 0) >= PASS_LIMIT:  # PASS_LIMIT = 2
    return False
```

Today's line `item.item_id not in edition.history.featured and … not in edition.history.opened`
(`:66-69`) keeps its meaning for carry-over and reads `edition.memory.opened`.

**b. Series continuity — `editor/signals.py` `continuity()` (:66-80), one gate.** The signal exists
and scores nothing for two reasons: it needs the reader to have **marked** the series
(`:71` `item.series_id not in edition.favourites.series_ids`), and `History.series_printed` is never
filled. Widen the gate to the reader's own reading:

```python
followed = item.series_id in edition.favourites.series_ids  # marked
read = edition.memory.series_read.get(item.series_id) is not None  # read
if not followed and not read:
    return 0, None
```

The existing `continuity` sentence in `backend/app/curated/styles/magazine/words.json` already
states "The next part of {series} … The paper printed part {prev} on {prev_date}". Its `says` drops
"which you follow" for "which you read" and its `control` becomes **Memory**, because a favourite
and a reading are now both reasons the paper follows a series. **No new code**: arch.md §6A's
`series_next` would be a second sentence for one fact, which rule 4 forbids.

**c. Not `editor/stories.py`.** `group_stories` groups items about **one event** by shared text
(`stories.py:84-131`), and its `member_reasons` state why an item joined a story (`:64-80`). Two
parts of a series share a series id and never share text, so continuity is not a story member.
Evidence: the plan already states `Feature.series`/`Feature.part` per feature (ADR-0096 §1), and
`stories.py` reads neither. A test that a part-9 item joins no story with the part-8 item proves the
split.

**d. The colophon — `editor/memory.py`, §8 below.**

## 6. Reason codes and parameters

Four codes, all `kind="editor"`, all recorded in `docs/composition.md` §5's appendix and in
`backend/app/curated/styles/magazine/words.json`. `kind` is a closed `Literal`
(`contracts/common.py:68`); `editor` already names "the editor decided this", so no kind is added and
the generated client does not change shape.

| code | when it is written | params | the style prints |
|---|---|---|---|
| `reader_finished` | the item is in `memory.finished`, so the paper leaves it out | `depth_bp`, `day`, `edition_number` | "You read this to the end on Tuesday 4 November. The paper leaves it for you." |
| `reader_dismissed` | the item is in `memory.dismissed` | `day` | "You set this aside on Tuesday 4 November. The paper does not offer it again." |
| `reader_passed_twice` | `memory.passed[item] >= PASS_LIMIT` | `passes`, `first_day`, `last_day` | "This was on the page twice and you did not open it. The paper does not offer it again." |
| `continuity` **(existing, widened)** | §5.2b | `series`, `prev`, `prev_date` | "The next part of {series}, which you read. The paper printed part {prev} on {prev_date}." |

Where the three retirement codes are recorded: `EditorialPlan.retired_reasons: dict[str, Reason]`,
beside the two dicts that already carry a reason per id (`rundown_reasons`,
`desk_reasons` — `contracts/editorial.py:370-378`). A retired item is neither a feature nor a
rundown row, so it has no page; without one field its reason would be computed and thrown away.
The field is what makes "every effect prints its reason" true and checkable ten editions later.

The Memory panel does **not** read these reasons from the plan. It reads the record (§9), because a
retirement is the reader's own fact and must survive a paper that no longer composes.

## 7. The retirement state machine

One state per **reader and item**, computed from the rows (§3.3) and from what the editions printed.
The state is never stored: it is a function of `item_reads` and `edition_items`. That is what lets
`Forget` change the state honestly and lets a bug be a fixed query rather than a backfill.

`passes(item)` = rows where `(passed_at IS NOT NULL OR (seen_at IS NOT NULL AND read_at IS NULL))
AND dismissed_at IS NULL`. `finished` = some row with `depth_bp >= FINISH_BP AND passed_at IS NULL`.

| state | meaning | event | next state |
|---|---|---|---|
| `UNSEEN` | the paper never printed it | the paper prints it | `PRINTED` |
| `PRINTED` | printed, and the reader has not acted on it. **A piece never shown is here, and here is not a pass** | its page is displayed for `PAGE_DWELL_MS`, unopened | `PASSED_1` |
| `PRINTED` | | the reader opens it | `OPENED` |
| `PRINTED` | | the reader dismisses it | `RETIRED(dismissed)` |
| `PASSED_1` | one unopened pass | the paper prints it again, and the page is displayed, unopened | `RETIRED(passed_twice)` |
| `PASSED_1` | | the paper prints it again, and the reader never reaches its page | `PASSED_1` (unchanged: never shown is not a pass) |
| `PASSED_1` | | the reader opens it | `OPENED` |
| `PASSED_1` | | the reader dismisses it | `RETIRED(dismissed)` |
| `OPENED` | opened, `depth_bp < FINISH_BP`, more than ten seconds | `depth_bp` reaches `FINISH_BP` | `FINISHED` |
| `OPENED` | | the reader leaves within `QUICK_LEAVE_MS` | `PASSED_1`, or `RETIRED(passed_twice)` when it is the second pass (`passed_at` overrides that row's depth) |
| `OPENED` | | the reader dismisses it | `RETIRED(dismissed)` |
| `FINISHED` | read to 90% or more | the paper would print it | `RETIRED(finished)` |
| `RETIRED` | finished, dismissed, or passed twice | any reading act | `RETIRED` (no act un-retires a piece; only `Forget` clears the opens, and it does not clear a pass or a dismiss) |
| `RETIRED(finished)` | | `Forget what I opened` clears `read_at`, `depth_bp`, `passed_at` | `PRINTED` |
| `RETIRED(dismissed)` / `RETIRED(passed_twice)` | | `Forget what I opened` | `RETIRED` (unchanged: the reader asked the paper to forget what they *opened*, not what they refused) |

Four rules the table states and the code must not restate:

1. **A pass needs a display and a dwell.** A printed page the reader never reached is not a pass.
2. **Ten seconds beats 100%.** A quick leave is a pass whatever the depth says.
3. **Two is the limit.** `PASS_LIMIT = 2`; a piece retires on the second pass, not the third.
4. **Monotonic means never un-retired.** Only clearing the opens moves a state backwards, and only
   for a finish.

## 8. The colophon's Tomorrow line

One pure function, one module, one responsibility:

```python
# backend/app/curated/editor/memory.py — what the reader's record says about today's pool
def tomorrow(pool: Sequence[ItemFacts], memory: Memory) -> Tomorrow | None:
    """The next part of a series the reader is up to date with, when today's pool holds it.

    The day is the item's own time axis, never a prediction: the paper states a date only when
    the pool carries one (design §3, no invented text)."""
```

Candidates: a series in `memory.series_read` where the pool holds an item with that `series_id` and
a higher `episode`. The answer is the earliest such date, tie-broken by part, and `None` when the
pool holds no later part — a paper does not guess that part 10 exists.

`EditorialPlan.colophon: Colophon | None` carries it, with one field:

```python
class Colophon(CuratedModel):
    tomorrow: Tomorrow | None = None


class Tomorrow(CuratedModel):
    series: str  # the series' own name, as the source prints it
    series_id: str
    item_id: str  # the item the line points at, for the ledger's ids
    part: int = Field(ge=0)  # the part that is due (ItemFacts.episode)
    day: date  # the day the pool states, from the item's time axis
    prev_part: int = Field(ge=0)  # the part the reader read
```

**The ledger key.** The line prints the part ordinal, and §1 admits no printed number that is not
keyed: `ledger.put("colophon.tomorrow", tomorrow.part, "items", ids=[tomorrow.item_id])`
(`editor/ledger.py`, beside the `edition.*` and `desk.*` puts at `:235-296`). Unit `items` is honest:
the number counts parts, and furniture reads `.value` rather than `display()`
(`contracts/editorial.py:236-238`). The key exists only in an edition that prints the line, so a
paper with nothing to say has no key and the furniture prints no line.

Arch.md §6A said the line is "ledger-keyed numbers like every other count". It is one number, and it
is a part ordinal rather than a count of minutes or items. Widening `LedgerNumber.unit` for an
ordinal would be a contract change that buys nothing: the furniture reads `.value`, and a judge can
bind the figure to the series through `ids`.

## 9. The Memory panel

The reader's control stays the one settings row ADR-0096 §4 proposed, and it grows the depth the
owner asked to be visible:

> **Memory** — This paper remembers 41 stories from its last 14 editions. You opened 6, and you read
> 2 of them to the end. **[What the paper remembers]** · **[Forget what I opened]**

- The counts come from `GET /v1/reads/summary`: `printed`, `opened`, `finished`, `retired`. They are
  computed from the record, never stored.
- **Depth is visible:** the panel lists up to `PANEL_ROWS = 20` pieces the reader opened, newest
  first, each with its depth as a share ("you read 40% of this") and its state (open, finished,
  passed, dismissed). Titles are resolved at display time from the reader's own editions; the record
  stores ids only.
- The **Forget** button calls `DELETE /v1/reads` and says in one sentence what it does: it clears
  what you opened and how far you read, and the paper keeps the pieces you set aside. One sentence is
  the reader's whole model of the control.
- Depth never leaves this panel. No page, no desk and no weight reads it: the ranker reads
  `finished`, `dismissed` and `passed` — three yes/no facts — and `depth_bp` is opened by exactly two
  readers, the finish predicate and this panel. `test_depth_never_reaches_a_weight` proves it by
  composing the same pool at depth 2000 and at 9500 and asserting the two plans differ only in the
  features the finish rule removes.

## 10. Privacy and the no-logging invariant

- The store stays **ids, timestamps and one small integer**: `user_id`, `edition_id`, `item_id`,
  four instants, one `SMALLINT`. No title, deck, body, picture or URL is stored by this design.
- Depth is the reader's own behaviour about their own paper. It is read by two things (§9), shown in
  one panel, cleared by one button, and never sent by the paper to a model, a source or a third
  party. Nothing in `features/` or `decision/` (`spec` tier) changes.
- Every statement is scoped by `user_id`, and the editor's read by `profile_id` through the edition.
  Another reader's edition is a 404 from the statement itself.
- **No log states an id, a depth or an item.** The API logs a route and a status, as today. The
  dev outcome read prints counts and ids to a terminal only.
- Account deletion deletes `item_reads` with the edition (`ON DELETE CASCADE`), so a deleted paper
  takes its reader's record with it.

## 11. Migration and back-compatibility

| fact | back-compatible because |
|---|---|
| the four new columns | nullable or defaulted, so an existing row reads as "opened, depth 0, no pass, no dismiss"; the stored `read_at` keeps its meaning |
| `read_at` becoming nullable | one line changes in `list_for_edition` (`repositories/read_state.py::list_for_edition`); `curated_history`'s opened read already filters `read_at >= :since`, which excludes NULL through three-valued logic |
| the plan's new fields (`Inputs.memory`, `retired_reasons`, `colophon`) | every one defaults, so a version-3 plan still validates and reads as "no memory" |
| `SCHEMA_VERSION` `"3"` → `"4"` | rides the one bump ADR-0096 §1 already claims; `composer_version` reads `curated/4`; ADR-0088 a10's rule for a shape change |
| a paper composed before this amendment | its editions keep no depth; the editor's answer for every consumer is today's behaviour, so no existing edition changes |
| `History.opened` → `Memory.opened` | ADR-0096 phase 2 has not landed; the two consumers are in this change |

No backfill is invented. A reader's history before this amendment is one open row per open, which
reads as `opened`, `depth_bp = 0`, not finished — the truth.

## 12. Phases

Each phase is PR-sized, falsifier first (red before green), and none changes an edition the reader
already has.

| phase | scope | files | the red-first test | evidence |
|---|---|---|---|---|
| **1. The row** | the DDL and the one write path | `backend/migrations/versions/20261124_0900_0024_reader_depth.py`; `backend/app/repositories/reads.py` (`record`, `list_for_edition` filter); `backend/app/api/v1/reads.py` (`PUT`, `DELETE /v1/reads`) | `backend/tests/test_reads.py::test_depth_rises_and_never_falls` (2000 → 9500 → 4000 leaves 9500); `::test_a_page_pass_shows_no_open`; `::test_another_edition_is_404_for_a_depth_write` | `make verify-fast`; the DDL in `docs/schema.md` §3.5 |
| **2. The browser** | measure and emit | `frontend/src/lib/reader/memory.ts` (new: `depthBp`, `nextDepthStep`, `seenItemIds`, `quickLeave`); `ArticleReader.svelte` (scroll + close); `state.svelte.ts` (`recordOpen` widens to `recordRead`); `lib/api/reads.ts`; `routes/api/editions/[id]/reads/[itemId]/+server.ts` (PUT) | `frontend/src/lib/reader/memory.test.ts`: deciles 1→10 → exactly ten sends; a 1.8 s display of page `P3` names its three items; a 0.9 s display names none; `openOutcome.test.ts` gains "a 4 s open sends `passed`" (red before the change) | Vitest; one Playwright case that scrolls a real article and reads the row back through the fake API |
| **3. The editor's input** | one value, one read | `contracts/editorial.py` (`Memory`, `ReadPart`, `Inputs.memory`), `editor/types.py` (`Edition.memory`), `repositories/curated_history.py` (the reader read), `services/curated_compose.py` (`History` → `Memory`) | `backend/tests/test_curated_memory_repo.py`: two readers and two papers, four combinations, each memory sees only its own; a memory built from a stored edition equals the memory the compose was handed | `make verify-fast` |
| **4. Retirement** | the state machine's one effect | `editor/select.py` (`eligible`), `contracts/editorial.py` (`retired_reasons`), `styles/magazine/words.json` (three sentences) | `backend/tests/test_curated_retirement.py`: a finished item is not featured **and not in the rundown**; a passed-once item prints once more; a passed-twice item does not; a never-shown item is still eligible after two editions | plan dump diff: an empty memory reproduces today's plan byte for byte |
| **5. Continuity and Tomorrow** | one gate, one function | `editor/signals.py` (`continuity` gate), `editor/memory.py` (`tomorrow`), `editor/ledger.py` (`colophon.tomorrow`), `contracts/editorial.py` (`Colophon`, `Tomorrow`), `words.json` | `backend/tests/test_curated_tomorrow.py`: a part the reader read with a later part in the pool prints the line and the ledger key; a favourite with no reading still scores `continuity`; no later part in the pool → no line, no key | the reason's `prev` equals the stored earlier part, not a recomputation |
| **6. The panel** | counts, depth, one button | `backend/app/api/v1/reads.py` (`GET /v1/reads/summary`), `routes/api/reads/+server.ts`, `routes/api/reads/summary/+server.ts`, the Memory row in `frontend/src/routes/papers/[slug]/settings` | `backend/tests/test_read_summary.py`: the counts equal a direct query; **Forget** leaves passes, dismissals, editions and page plans untouched | one Playwright case; the e2e asserts the row's counts against the fake API |

Phase 3 needs phase 1 and 2 to have produced anything, so it ships behind an empty memory and reads
as "no memory" until the reader reads. Phases 4–6 are each independently reversible.

## 13. Seams and doc triggers

| path | seam or trigger | tier |
|---|---|---|
| `backend/migrations/versions/` | schema (`harness/harness.toml` doc trigger: auto, and a schema *decision* drafts an ADR) | **gated** — this ADR |
| `backend/app/repositories/reads.py`, `curated_history.py` | `warn_paths` (`harness.toml`), schema and scoping | **gated** — this ADR |
| `docs/schema.md` §3.5, `docs/data-model.md` §8 | the schema's and the retention's source of truth | **gated** — this ADR |
| `backend/app/api/v1/reads.py` | API (auto: regenerate the TS client) + auth/API review | **auto** for the client, **gated** for `docs/auth-and-api.md` |
| `backend/app/curated/contracts/editorial.py`, `editor/{types,select,signals,ledger,memory}.py` | the curated engine's contracts (ADR-0088 a10) — a shape change raises the schema version and amends the ADR | **gated** — this ADR |
| `backend/app/curated/styles/magazine/words.json` | the paper's words | **gated** — this ADR |
| `docs/composition.md` §5 | the reason-code appendix | **gated** — this ADR records three codes |
| `frontend/src/lib/reader/`, `lib/api/reads.ts`, `routes/api/reads*` | no doc trigger names them; `frontend/src/lib/renderers/` is gated and is not touched | review only, and `harness task update --full` because the change is frontend |
| `backend/app/core/retention.py` | the retention registry | **not touched**: nothing new pins `item_versions` |
| `backend/app/features/`, `backend/app/decision/` | the §12 decision-model seam (`spec` tier) | **not touched**. No learned weight reads depth (§9) |
| `docs/extension-seams.md` §2 item 6 (derived data in side tables keyed by item version) | the rule this amendment obeys: `item_reads` keys items, not versions, and stores no derived item fact | **no change**; §2 item 4's registry is untouched |
| `docs/adr/0088-amendment-10-the-edited-paper.md` §6e | the binding owner spec | binding; this ADR implements it |

Nothing here is `spec` tier, so this amendment needs no human review *for a seam*; it needs one
because it changes a contract, a table and a reader-visible surface.

## 14. Consequences

### Positive

- **One row, one write path, one read.** Every act the owner named is one monotonic merge into the
  row `item_reads` already keys, so a duplicate, a retry or a reload cannot corrupt the memory and
  the server needs no counter and no limiter.
- **The retirement rules are a table, not code spread over three modules.** `eligible()` is the one
  place the paper refuses a piece, and its three clauses read like the owner's sentences.
- **`History` and `Memory` each answer one question.** The day factor and "previously" read what the
  paper printed; retirement and continuity read what the reader did.
- **A dead signal comes alive with no new code.** `continuity`'s gate widens by one clause and its
  input is filled by ADR-0096 phase 2; `series_next` is not invented.
- **Depth is bounded where it is produced.** Eleven writes per piece per visit, and depth appears in
  exactly two readers, so the owner's "no hidden learned weight" is a property of the code rather
  than a promise.

### Negative

- `item_reads` stops meaning "the reader opened this". It becomes "the reader acted on this", which
  is why `read_at` must become nullable and one existing read needs `WHERE read_at IS NOT NULL`. The
  alternative — a second table — costs more.
- A pass is an inference. A reader who flips through the paper slowly enough to dwell 1.5 s on every
  page accumulates a pass on every piece, and two such days retire the edition. `PAGE_DWELL_MS` is
  the only brake, so it must be set once deliberately and left alone (§16 Q3).
- The panel is a settings surface, and settings-v5 arrives with the DK0442 cutover; the row may wait
  for that surface without losing anything, because the record accrues from phase 1.
- The Tomorrow line needs a colophon that does not exist. This amendment records the fact and the
  ledger key; the furniture is otherwise the art-direction lane's (arch.md §6B).

### Neutral

- `depth_bp` is a share of the **rendered** piece, so a page with a large picture is a longer scroll
  than its words alone. That is the reader's own experience of length, which is what the rule says
  ("as a share of the piece's length").
- A piece that fits one screen reports 100% the moment the reader scrolls once — so a short brief is
  finished quickly, unless the ten-second rule makes it a pass first. Both are the owner's words.
- A legacy (pre-curated) edition has no page plan, so it records no page pass: the mapping from a
  page to its items is the plan's. Opens and depth still record, because they need no plan.

## 15. Rejected alternatives

- **A new `item_dwell` table** keyed `(user, edition, item)`. Rejected: it copies the key, the
  cascade and the scoping that `item_reads` already has, and every editor question becomes a join
  between two stores for one piece.
- **A per-item table `reader_state`** with counters for passes. Rejected: a pass is per edition ("a
  later edition" is the owner's word), so the counter would have to know which editions printed the
  piece; a row per interaction states it and needs no maintenance.
- **A `finished` boolean column.** Rejected: the owner defines a finish as a predicate over depth, and
  a stored boolean can disagree with the depth it derives from. A predicate cannot.
- **Storing depth in the editorial plan.** Rejected: the plan is the edition's frozen decision, and a
  depth changes after the edition prints. Writing it there would update a frozen row.
- **A blob of JSON (`reader_state -> jsonb`) instead of columns.** Rejected: four columns with three
  `CHECK`s are provable by the database; a blob is provable only by application code.
- **IntersectionObserver on each item control** to detect a page seen. Rejected: the paper is a
  spread book, so the reader already knows which pages are on screen (`readerModel.ts:59-79`) and
  which items they hold (`planPageOf(page).refs`). An observer per item would re-derive a value the
  camera holds, measure the DOM instead of the model, and still need the dwell timer.
- **A separate `POST` per act** (`/depth`, `/pass`, `/dismiss`). Rejected: three routes, three
  proxies, three client functions and three repository methods for one row and one statement.
- **A `series_next` code.** Rejected: `continuity` already states exactly this fact with exactly
  these params (`editor/signals.py::continuity`, `words.json` `continuity`). Widening its gate is one clause; a
  second code would be the same sentence twice (rule 4).
- **`Forget` deleting every row.** Rejected: it would silently un-retire a piece the reader
  dismissed, which is the one thing a dismiss is for.
- **A rate limiter on the depth route.** Rejected: the client sends on a rising decile and the
  server's write is one monotonic update on one row. A limiter would add a bucket, a clock and a
  failure mode for a load the decile rule already bounds.
- **Depth as a ranker weight.** Rejected by the owner ("no hidden learned weights"), and by §9: the
  ranker never reads `depth_bp`.

## 16. Owner questions

Recommendation first in each answer. Q1 changes phase 4 and the code list in §6; Q2 changes the
**forget** statement in §2 and the panel's button in phase 6; Q3 changes one constant in phase 2.

**Q1 — What is a dismiss?** There is no dismiss control in the product today.
- **A (recommended).** One control, "Not this one", on the item in the paper and in the article
  overlay, writing `dismissed_at`. It is the only way a reader can say "never again" without waiting
  for a second pass, and it is what the owner's word means.
- **B.** Treat the second unopened pass as the only dismissal and drop `reader_dismissed`. Cheapest,
  but then nothing a reader can do produces the reason the owner named.

**Q2 — Does "Forget what I opened" clear the whole record or only the reading?**
- **A (recommended).** Only the reading: `read_at`, `passed_at` and `depth_bp` are cleared, so a
  finished piece may return. Passes and dismissals survive, so a retired piece stays retired. This is
  what the button's name says.
- **B.** Clear every row. One statement, but it un-retires pieces the reader set aside.

**Q3 — How long must a page be on screen to count as seen?** `PAGE_DWELL_MS`.
- **A (recommended). 1500 ms**, continuous, per visit. Long enough that flipping through a 40-page
  paper in ten seconds passes nothing; short enough that a page the reader looked at counts.
- **B. 3000 ms.** Safer against accidental retirement, but a reader who scans a spread for two
  seconds never accumulates a pass, so a piece the paper is wrong about keeps printing.
- **C. Let the owner of the reader feel it.** Not recommended: it is not a perceivable choice a
  reader can explain, and the configurability rule says keep it internal.

**Assumptions I am building on, restated:**
1. The record is the widened `item_reads`, and `read_at` becomes nullable (§3).
2. `Memory` is a contract on `Inputs` (the `favourites` pattern), and `History.opened` moves to it
   (§5.1).
3. `continuity` is the series reason; `series_next` is not added (§5.2b).
4. Depth is visible in the Memory panel and read by the finish predicate only (§9).
5. Everything here rides the one `SCHEMA_VERSION` 3 → 4 bump that ADR-0096 §1 already claims (§11).

## 17. References

- `docs/adr/0088-amendment-10-the-edited-paper.md` §6e (the binding owner spec, 23 November 2026)
- `docs/adr/0096-the-paper-remembers-in-ids.md` §1 (frozen facts, no new table), §2 (`History`), §3c
  (the writer), §4 (the panel), §5 (privacy), §Alternatives ("scroll depth, rejected for now")
- `docs/data-model.md` §8 (append-only editions, the retention matrix), §9 (reading marks)
- `docs/schema.md` §3.5 (`item_reads`, `edition_page_plans`), §5 (prefer a side table)
- `docs/extension-seams.md` §2 items 4 and 6, §3 (what is deliberately not reserved)
- `docs/auth-and-api.md` §4 (endpoints), §5 (the SvelteKit side is the only browser door)
- `docs/composition.md` §5 (the reason-code appendix), ADR-0088 a10 §1 (the one ledger)
- `harness-local/inbox/arch.md` §6A (memory as a typed per-user editor input)
- `harness/harness.toml` `[doc_triggers]` (`backend/app/curated/`, `repositories/`, `migrations/`,
  `docs/`, `api/`), `[seam_warn] warn_paths`
- Code re-read for this amendment: `backend/app/repositories/read_state.py::list_for_edition`,
  `backend/app/repositories/reads.py::record`,
  `backend/app/repositories/curated_history.py:28-62`, `backend/app/api/v1/reads.py:44-88`,
  `backend/app/services/curated_compose.py:522-555`, `backend/app/curated/editor/types.py:29-70`,
  `backend/app/curated/editor/select.py:56-70`, `backend/app/curated/editor/signals.py:55-96`,
  `backend/app/curated/editor/stories.py:63-131`, `backend/app/curated/editor/ledger.py:126-140`,
  `backend/app/curated/contracts/editorial.py:131-156,220-266,337-383`,
  `backend/app/curated/contracts/common.py:17,44-70`, `backend/app/curated/contracts/page_plan.py:255`,
  `backend/app/curated/probes/outcomes.py:1-63`,
  `backend/migrations/versions/20261022_0900_0010_item_reads.py:24-56`,
  `frontend/src/lib/reader/state.svelte.ts:601-640`,
  `frontend/src/lib/reader/ArticleReader.svelte:487-497,645-660`,
  `frontend/src/lib/reader/readerModel.ts:14-110`,
  `frontend/src/lib/curated/reader.ts:15-40`, `frontend/src/lib/api/reads.ts:1-38`,
  `frontend/src/routes/api/editions/[id]/reads/+server.ts`, `frontend/src/lib/reader/openOutcome.test.ts`
