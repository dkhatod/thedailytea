---
id: TASK-DK0464
title: "Build the paper's memory: an id-only record of what earlier editions printed and what the reader opened"
owner: "Dhruv Khatod"
branch: ""
base: "ca7819dfbe2984cfa24883b1c8bd3f29ba2662cc"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

Three consumers read one durable, user-scoped, id-only memory of what earlier editions printed and
what the reader opened: the §14.4 day factor stops being pinned to 1 (after 14 editions), a feature
states "Update · …" or "Part 7 of 12 · the paper printed part 6 on Tuesday 4 November, p. 4" with no
invented word, and §7.3's outcome measure exists as a real record with a dev read over it. Done
means: `ADR-0096` is accepted, the five phases below are merged in order, and each phase's falsifier
passes on real stored editions.

## Non-goals

- No cross-day story grouping. A *different* item about the same event days later still needs the
  `editor/stories.py` window decision and its own recall measurement (the 72 h matcher finds 1 of 13
  follow-ups 79–205 h apart). This task stores every id that decision would need and stops there.
- No learned ranker, no model, no `DecisionProvider` consumer. The memory is read *through* §7.3's
  existing narrow seam; the seam does not change.
- No new table and no migration. No `RETENTION_REGISTRY` change (nothing new pins `item_versions`).
- No scroll-depth, dwell-time or per-section telemetry. An open is an open.
- Nothing in `backend/app/features/` or `backend/app/decision/` (`spec` tier).
- No frontend design work beyond one settings row and one proxy route.

## Definition

- **Assumptions and readings:** (1) "Memory" means *the paper's own back numbers*, not a new content
  store, so the mechanism derives from the immutable editions and freezes only the two facts they
  cannot recover. (2) `EditionMemory` is a concept, not a new type name: the value already exists as
  `curated/editor/types.py:35` `History`, and it is widened rather than duplicated (AGENTS.md rule 4).
  (3) `item_reads` is the outcome record — it already exists and is already user-scoped — so
  "outcomes" is a *writer* and an *evaluation read*, not a table. (4) The `room.day_factor` code the
  brief named is not added: the factor's number is data (`DeskPlan.day_weight`), and the page keeps
  its existing "a heavy day" / "a quiet day" words (ADR-0096 §3a).
- **Questions asked:** three, to `OakNova` in `harness-local/inbox/oaknova.md` (22 Nov 2026): Q1 the
  reach of previously/update, Q2 the reader's control, Q3 who writes an outcome. Recommendations
  A/A/A, restated in ADR-0096 §3b, §4 and §3c. No answer yet; A/A/A is the most reversible option and
  each is reversible without a migration.
- **Beyond the ask:** two defects surfaced by mapping the record, both cheap to close here.
  `History.series_printed` and `History.source_cadence` are declared and never filled, so
  `signals.continuity` and `signals.rarity` score 0 for every item — phase 2 fills
  `series_printed`. And `item_reads` is empty in production: no browser code calls `mark_read`, so
  §7.3's measure has never accrued — phase 5 adds the writer. A top engineer also refuses to store
  what the edition already froze, which is why there is no new table.
- **Raw material:** `docs/adr/0096-the-paper-remembers-in-ids.md` (the design, with every file:line);
  `docs/curated-edition-design.md` §2 signal 5 (:48), §7.3 (:375-391), §9 item 5 (:419), §12.7
  (:574-583), §14.4 (:752-784); `docs/data-model.md` §8 (:233-267); `docs/schema.md` §3.4–§3.5
  (:480-569, :774-795); the code as it stands at `ca7819df` —
  `repositories/curated_history.py:28-62`, `repositories/reads.py:36-58`,
  `repositories/page_plans.py:43-76`, `services/curated_compose.py:72,262-283,303-341,520-568`,
  `curated/editor/types.py:27-48`, `curated/editor/signals.py:64-96`,
  `curated/editor/desk_plan.py:76-79,300-330`, `curated/editor/ledger.py:62-79`,
  `curated/contracts/editorial.py:81-87,250-266`; real editions in a dev database, so every
  falsifier reads a stored plan rather than a hand-built dict where it can.
- **Method and tools:** test-driven, one phase per PR-sized change, falsifier first. Red before
  green on every behaviour. `harness-local/agent-workflow/memguard.sh 1500 300` around pytest; only
  this task's test files. `test_curated_page_plans_repo.py` is the model for a DB-backed falsifier
  built for two users.
- **Independent proof:** (1) a compose of the same pool with an empty memory and with a 14-edition
  memory must differ *only* in desk shares — every other field of `EditorialPlan` identical, proved
  by dumping both plans and diffing. (2) The page a "previously" reason states is checked against
  the page plan the *reader draws* for that earlier edition, not against the reason's own value.
  (3) `make verify-fast`, then the full gate, on the final revision; the record is proved by reading
  a real edition's `composer_plan` back and getting the same `EditionMemory` the compose was handed.
- **Rewritten ask:** Build one memory that serves the day factor, "previously"/"update" and the
  outcome measure, by deriving it from the immutable editions and `item_reads` plus one frozen day
  weight per desk per edition and one frozen series link per feature; read it through one
  user-scoped repository statement into the pure `History` value; give the reader a counted panel
  and one "Forget what I opened" control; and ship it in five phases, each with a falsifier, none of
  which changes an edition the reader already has.

## Budget

- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds. The
  five phases are separable: phase 1 alone (the two frozen fields) is a day's work; phase 3 cannot
  start until 14 real editions exist, which is calendar time, not effort.

## Exception policy

- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the curated editor (through `History`), the contents page and the
  feature reasons (the reader), and the §7.3 seam (a later model). Each must receive the same value;
  if any of them gets a different answer to "when did the paper print this", the memory is wrong.
- **Plausible failure:** the two look-alike traps. (a) A page number read from the editorial plan
  instead of the page plan — the editor knows no pixels, so it would be a competing answer to
  "which page". (b) A day factor computed from the weights the paper *printed* rather than the
  weights the desk *had*: a desk whose share was cut also loses `W_today`, and the factor becomes a
  feedback loop that shrinks a busy desk for two weeks. The falsifier for (b) is a synthetic history
  where a desk's material was heavy but its room was cut: the factor must still grow.
- **Falsifier:** each phase names one test that fails at baseline, in the Plan below. The valid case
  that must keep passing is a paper with no history at all: byte-identical `EditorialPlan` to today.

## Plan

1. **Store (ADR-0096 §1).** `contracts/editorial.py`: `DeskPlan.day_weight: int` and
   `Feature.series: str | None`, `Feature.part: int | None`; `contracts/common.py` `SCHEMA_VERSION`
   `"3"` → `"4"`; both fields filled where the desk plan and the feature list are built
   (`editor/desk_plan.py`, `editor/plan.py`). Two retention-matrix rows in `docs/data-model.md` for
   `item_reads` and `edition_page_plans`; no `RETENTION_REGISTRY` change; no migration.
   *Falsifier:* a plan dumped from a real compose validates at version 4 and carries a `day_weight`
   for every reading desk; a version-3 plan still validates (the field is defaulted) and reads as
   "no history".
2. **Interface (ADR-0096 §2).** `editor/types.py`: `Placed`, widened `Printed`, `History` gains
   `placed` and `desk_weights`; `repositories/curated_history.py` grows into the one read with the
   three named windows (`PLACED_DAYS`, `DESK_EDITIONS`, `OPENED_DAYS`) and the bounded page read
   (`MAX_PAGE_READS`); `services/curated_compose.py` maps it into `History`, one place, as today.
   *Falsifier:* a two-user test where the stranger's editions are invisible (the shape of
   `test_curated_page_plans_repo.py:150-160`); a test that a memory built from a stored edition
   equals the memory the compose was handed.
3. **Day factor (ADR-0096 §3a).** `editor/ledger.py`: `day_factors(today, usual)` beside the clamp
   it already has; `editor/desk_plan.py:76-79` reads it. Factor `1.0` below `DAY_FACTOR_MIN = 14`
   editions and when `W_usual == 0`.
   *Falsifier:* the cut-but-heavy falsifier from the Evidence plan; and an empty memory reproduces
   today's plan exactly.
4. **Previously / Update (ADR-0096 §3b).** New `editor/memory.py` with one function
   `annotate(item, edition) -> Reason | None`, called where `Feature.reasons` is built; two
   `reason_text` sentences in `styles/magazine/words.json`; the date-only variant for an earlier
   edition with no page plan.
   *Falsifier:* the reason's `prev_page` equals the page the earlier edition's *page plan* states;
   an item with no history gets no reason, and an episode whose earlier part printed later gets
   none.
5. **Outcomes (ADR-0096 §3c, §4).** A SvelteKit route `api/editions/[id]/reads/+server.ts` proxying
   the existing `POST /v1/editions/{id}/reads`, called when the article opens from the paper; the
   **Memory** row in paper settings (two counts and "Forget what I opened", backed by the existing
   `DELETE`); `curated/dev/outcomes.py` answering "for the last N editions, which features the
   reader opened, with desk and weight".
   *Falsifier:* an open from the reader writes exactly one `item_reads` row for the right item;
   the panel's counts equal a direct query; "Forget" leaves editions, page plans and the day factor
   untouched; the dev read prints counts and ids only.

## Progress
- 2026-11-22: the owner ACCEPTED ADR-0096 with A/A/A: Previously and Update reach the same series and the same item; settings show counts plus Forget what I opened; an outcome is opening the article from the paper. Sequencing: after Ledger8 (contracts, SCHEMA 3→4 joins that wave's single bump).

- 2026-11-23: `MemoryADR` mapped the record, drafted `ADR-0096` (status proposed) and created this
  task with the five-phase Plan. Design and docs only: no code, no migration, no git, no
  `make verify-*`. Two defects named in the Definition (the two never-filled `History` fields; the
  never-written `item_reads`) are fixed by phase 2 and phase 5 rather than in a side change.

- 2026-11-23 (**phase 5, the writer**, `Outcomes`): the reader now records an outcome, and the
  measure §7.3 names has a producer for the first time.
  - `frontend/src/routes/api/editions/[id]/reads/+server.ts` (POST) and
    `…/reads/[itemId]/+server.ts` (DELETE) proxy the existing API routes through `contentProxy`:
    session-scoped, another reader's edition is the API's 404, a 204 stays an empty 204. Both ids
    are passed through untouched — the API owns what a valid id is, so the proxy never re-decides
    one (a second answer to "is this item on the edition" is exactly what the repository's single
    statement exists to avoid).
  - `EditionPageData.editionId` is new and optional, set by `loadEdition`. The reader records the
    open in `ReaderState.openArticle`, so the Library's reader and the sample editions (no
    `editionId`) record nothing: an open from search is not an outcome from the paper. One POST
    per item per visit; the API is idempotent, so a re-open of a different item still records.
  - `backend/app/curated/dev/outcomes.py` answers "for the last N editions, which features the
    reader opened, with desk and weight" in one statement over `item_reads` and the stored
    `composer_plan`. `summarise` is pure; the printout is counts and ids only.
  - Tests: `frontend/src/lib/reader/openOutcome.test.ts` (one POST per item, none without an
    edition, the article opens when the record cannot be written);
    `frontend/src/routes/api/editions/[id]/reads/server.test.ts` (401 anonymous, 404 and 422
    passthrough, 204, forwarded session/host/origin, no exception leaked);
    `backend/tests/test_outcome_reads.py` (one open is exactly one row, a repeat writes none; the
    dev read names the opened feature with its desk and weight); `test_curated_outcomes.py` (the
    pure half); Playwright `frontend/src/routes/papers/edition.reads.e2e.ts` (opening a title from
    the paper posts exactly one read and the stand-in API holds it; red proved by disabling the
    call).
  - **Not built, on purpose:** the **Memory** row in paper settings (ADR-0096 §4). The panel is a
    settings-v5 surface and settings-v5 arrives with the DK0442 cutover, so the row waits for it.
    The `DELETE` proxy it will call is shipped and tested here.

## Recall
### 2026-11-23T04:07:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts

- `docs/adr/0096-the-paper-remembers-in-ids.md` — the design, status proposed.
- `harness-local/agent-workflow/evidence/memory/handoff.md` — the mapping and its evidence.
- `harness-local/inbox/oaknova.md` — the three owner questions and their recommendations.
- Phase 5: `frontend/src/lib/api/reads.ts` (the browser's door: `markRead`, `forgetRead`),
  `frontend/src/routes/api/editions/[id]/reads/` (POST and DELETE proxies plus their test),
  `frontend/src/lib/reader/openOutcome.test.ts`, `frontend/src/routes/papers/edition.reads.e2e.ts`,
  `frontend/tests/fake-api.mjs` (a `POST …/reads` handler and `__reads` so the e2e can read back
  what was recorded), `backend/app/curated/dev/outcomes.py`,
  `backend/tests/test_outcome_reads.py`, `backend/tests/test_curated_outcomes.py`.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The memory needs no new table | `docs/adr/0096-the-paper-remembers-in-ids.md` -> §1 table, each row a `docs/schema.md` line | 8 of 10 needed facts already stored; 2 absent (`W_today`, series link) | that a future consumer needs no third frozen fact |
| The day factor's only missing input is one number | `backend/app/curated/editor/desk_plan.py:76-79`; `editor/ledger.py:62-79` | the clamp and the apportionment exist; the factor is pinned to 1.0 | that the frozen `W_today` is the right measure of "a busy day" (needs real editions) |
| `item_reads` has no production writer | `grep -rn mark_read frontend/src` (only the generated client); `find frontend/src/routes/api -name +server.ts` (no reads route) | 1 reference, generated; 0 proxy routes | that no operator writes it by hand |
| Two selector signals are dead | `backend/app/services/curated_compose.py:553` passes 2 of 4 `History` fields; `editor/signals.py:64-96` reads the other two | `continuity` and `rarity` return `0, None` for every item | whether the owner wants rarity at all |
| No migration and no retention-registry change | the two new facts are JSON fields inside `editions.composer_plan`; nothing new references `item_versions` | 0 DDL changes, 0 registry changes; 2 matrix rows added to `docs/data-model.md` | that `item_reads` growth stays small at 100k editions |
| The paper records an open, once per item per visit | `frontend/src/lib/reader/openOutcome.test.ts` (unit, red proved); `frontend/src/routes/papers/edition.reads.e2e.ts` (Playwright, red proved by disabling the call) | opening a title posts 1 call with the edition's id and the item's id; a re-open of the same item posts nothing; an edition with no id posts nothing | that a reader with JavaScript off records an open (they do not: the reader is client-only, and the paper is still readable) |
| Another reader's edition is a 404, not a 403 | `reads/server.test.ts` (404/422 passthrough, 401 without a session); `backend/tests/test_reads.py::test_another_readers_edition_is_not_there` | the API's 404 reaches the browser unchanged; the route never invents a status | that a proxy cannot be used to enumerate another reader's edition ids (it answers 404 for every one it does not own) |
| One open is exactly one `item_reads` row | `backend/tests/test_outcome_reads.py::test_one_open_writes_exactly_one_row_and_a_repeat_writes_none` | 1 row after the first call, still 1 after the repeat; the row names the right edition and item | that a later schema change keeps `ON CONFLICT DO NOTHING` (this pins the behaviour, not the DDL) |
| The outcome read answers desk and weight from the stored plan | `test_outcome_reads.py::test_the_outcome_read_names_the_opened_feature_with_its_desk_and_weight`; `test_curated_outcomes.py` (pure half) | features in plan order with desk `read`/`watch`, weights 7/2, opened true/false from `item_reads` | that the e2e's fixture plan ids are production ids: `lead.json` names items with mockup ids (`d-reading-r1`), so the browser case proves the path, and the uuid the API requires is proved in the API's own tests |

## Blockers

- None. Phase 3 needs 14 real editions with a stored `day_weight`, which is calendar time after
  phase 1, not a blocker.
- The owner's answers to the three questions (Q1 reach, Q2 control, Q3 writer) can change phase 4
  and phase 5's shape, not phase 1–3. Recommendations stand if none arrives.
- Phase 5's **Memory** settings row is not built: it is a settings-v5 surface, and settings-v5
  arrives with the DK0442 cutover. The `DELETE` proxy it will call is shipped and proved. No
  reader-visible change is lost by waiting: nothing else on the panel exists yet.
- `backend/app/curated/dev/outcomes.py` reads `editorial -> features[].weight` and
  `editorial -> desks[].features`. If the contracts wave renames either, the read follows in the
  same change; it is a query, not a stored copy.

## Terminal Status

- **Current state:** NOT_STARTED. The design is drafted; the implementation has not begun.
- **Next action:** the owner rules on `ADR-0096` (accept, or amend §3a/§4). Then phase 1 starts,
  falsifier first, and `harness recall --domain composition --for TASK-DK0464` before it.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
