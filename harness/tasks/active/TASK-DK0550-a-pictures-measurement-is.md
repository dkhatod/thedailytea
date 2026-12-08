---
id: TASK-DK0550
title: "A picture's measurement is enrichment, paid off the reader's critical path"
owner: "Dhruv Khatod"
branch: ""
base: "625561846a739c5816e041492ef7ecb879eb1f27"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ingestion
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal

The ingest writes an item version fast (its stated size plus one 64 KB header read) and never
decodes; the decode is a background pass in the worker — after a scheduled ingest, and a bounded
slice before a first edition — that measures the paper's owed pictures into the address-keyed
store, off the reader's critical path. A repeat compose does no picture network work.

## Non-goals

Does not change the curated layer (it imports only contracts and reads `picture_facts`), the picture
facts store's layout or retention (ADR-0127), the data model, or the colophon's structured-reason
contract. No new table, job kind, migration, or dependency.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The page reads `picture_facts` from the stored version and never
  re-measures at render, so the decode must finish before the *next* render, not necessarily the
  first. I read "cut the bloat" as decoupling the measurement from the ingest's critical path,
  not lowering an allowance, because the coupling — not the cost — is the defect.
- **Questions asked:** none needed — the owner was absent and asked me to make the calls, draft
  ADRs, and implement fully; I recorded the options in ADR-0136 and chose the reversible one.
- **Beyond the ask:** A top backend engineer measures the real cost first (done: 238 s per source
  in the store, a whole-day run killed at 1.5 GB), names the wrongness (fetch and measure coupled,
  on the reader's path, redundant with the debt), and ships the decoupled design with a background
  pass plus a bounded first-edition slice, the difference stated as a structured reason.
- **Raw material:** the live performance report; `docs/adr/0127-*` (facts belong to the address;
  the debt is derived); `backend/app/services/picture_sizes.py` (the decode); `backend/app/worker.py`
  (the passes); `docs/picture-facts.md` (the contract the page reads).
- **Method and tools:** TDD falsifiers first (flip the ones that pinned the eager decode), then the
  decoupling across `ingest.py`, `ingest_store.py`, `worker.py`, `picture_owed.py`, `picture_sizes.py`;
  the `make verify-fast` components as the gate.
- **Independent proof:** the four worker gate falsifiers in `test_picture_maintenance_worker.py` plus
  the flipped `test_picture_sizes.py` falsifiers; the real consumer is the paper's next render
  reading the warm store.
- **Rewritten ask:** Remove the picture decode from the ingest's critical path; measure it as a
  background pass in the worker (a scheduled ingest) and a bounded slice before a first edition,
  so a repeat compose does no picture network work and a new paper's first render is only briefly
  plainer.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The next render reads the address-keyed store; a repeat compose must
  produce the paper without any picture decode, and a scheduled ingest's background pass must
  measure the owed slice into that store.
- **Plausible failure:** The decode could be "removed" while a first edition still blocks; a
  picture could be measured twice (wasting the download); a picture a pass did not reach could be
  wrongly stated `missing` instead of `skipped`.
- **Falsifier:** `test_a_repeat_compose_measures_nothing` (a repeat manual compose never calls
  `pay_owed_for_paper`), `test_a_scheduled_ingest_maintains_pictures_off_the_path` (a scheduled ingest
  calls it with `OWED_PER_INGEST`), and `test_an_ingest_run_records_the_size_and_decodes_nothing`
  (the ingest writes the header size, no quality numbers). The valid case that must pass: a first
  edition calls the pass with the on-path allowance.

## Plan
1. Measure the real cost of the eager path and confirm the page reads the store, not a re-measure.
2. Draft ADR-0136 (the decoupling decision) and the alternatives (lower allowance, lazy-at-render,
   a dedicated job, a library).
3. Flip the falsifiers that pinned the eager decode; remove the decode from `store_batch` /
   `run_ingest` and the dead wrappers from `picture_sizes.py`.
4. Add the background pass to `_run_ingest` (scheduled) and gate the compose pass on `first_edition`;
   add the four worker gate falsifiers.
5. Run the fast gate (ruff, pyrefly, import-linter, the affected test cluster) green.

## Progress
- 2026-12-04: Measured the eager path (238 s per source in the store; a whole-day run killed at
  1.5 GB), confirmed the page reads the stored `picture_facts`. Drafted ADR-0136. Decoupled the
  decode from the ingest (`store_batch` records the header size only), removed the dead wrappers
  (`QualityBudget`, `desk_for`, `measure_changed`, `MAX_QUALITY_PER_RUN`, `sized_item`), added the
  background pass to a scheduled ingest and gated the compose pass on `first_edition`.
- 2026-12-04: Flipped 5 falsifiers (`test_picture_sizes.py`, `test_picture_unmeasured.py`,
  `test_telemetry_ingest.py`) and added 4 gate falsifiers (`test_picture_maintenance_worker.py`).
  Fast gate green on this change's files: ruff clean, pyrefly 0 errors, import-linter 13 kept /
  0 broken, 76 affected tests pass (DB-gated route tests skipped — they test the picture HTTP route,
  not the ingest decode).
- 2026-12-04: Fixed the four pyrefly errors this change touched: the two in the new
  `test_picture_maintenance_worker.py` (guard `await_args` before reading `.kwargs`), the
  `SimpleNamespace`-for-`LoadedPlugin` in `test_telemetry_ingest.py` (type-ignore), and the
  `QualityBudget` import my removal broke in `scripts/corpus_measure.py` — a counting `_Decode`
  wrapper keeps the tool's read/skip report. `corpus_measure.py --help` and the 76 affected tests
  still pass. Left 9 pre-existing pyrefly errors (8 in `test_curated_*`, 1 in
  `test_performance_telemetry.py`) and 13 `check_sizes` over-ceiling files for a separate pass,
  per the owner.

## Recall
### 2026-12-04T21:55:50+00:00 ingestion: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- ADR-0136, `docs/adr/0136-a-pictures-measurement-is-enrichment.md` (status: proposed, for review).
- `backend/app/services/{ingest,ingest_store,picture_sizes,picture_owed}.py`, `backend/app/worker.py`.
- `backend/tests/{test_picture_sizes,test_picture_unmeasured,test_telemetry_ingest,test_picture_maintenance_worker}.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The ingest records the header size and never decodes | `backend/tests/test_picture_sizes.py::test_an_ingest_run_records_the_size_and_decodes_nothing` | passed | does not prove the background pass re-measures it afterwards |
| A repeat manual compose does no picture network work | `backend/tests/test_picture_maintenance_worker.py::test_a_repeat_compose_measures_nothing` | passed | does not prove the store is warm for a *brand-new* paper |
| A scheduled ingest pays the background slice off the path | `backend/tests/test_picture_maintenance_worker.py::test_a_scheduled_ingest_maintains_pictures_off_the_path` | passed | does not measure the real 238 s wall time (needs a live run) |
| A first edition pays the on-path allowance | `backend/tests/test_picture_maintenance_worker.py::test_a_first_edition_compose_maintains_a_bounded_slice` | passed | does not cover a manual *fetch* ingest (it pays nothing) |
| The affected picture/worker/telemetry tests stay green | `uv run pytest backend/tests/test_picture_sizes.py backend/tests/test_picture_maintenance_worker.py ...` (9 files) | 76 passed, 0 failed | DB-gated picture-route tests (need `TEST_DATABASE_URL`) were skipped |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- `make verify-fast` is red on **pre-existing** issues, none in this task's files: 9 pyrefly errors
  (8 in `test_curated_*`, 1 in `test_performance_telemetry.py`) and 13 `check_sizes` over-ceiling
  files. This task's files pass ruff, pyrefly (0 errors), import-linter (13/0), and their 76 tests.
  So this change is not gated to READY_FOR_REVIEW yet: the repo-wide gate is blocked by that debt.
  The DB-gated picture-route tests need `TEST_DATABASE_URL`; they exercise the picture HTTP route,
  not the ingest decode, so they are unaffected.

## Terminal Status
- **Current state:** this change is complete and green on its own files (ruff, pyrefly 0, import-linter
  13/0, 76 affected tests, `corpus_measure.py --help`). The repo-wide `make verify-fast` is blocked
  only by pre-existing issues (9 pyrefly in curated/performance tests, 13 check_sizes over-ceiling),
  none in this diff.
- **Next action:** the owner reviews ADR-0136 and the diff; then decide whether to clear the
  pre-existing pyrefly/check_sizes debt before gating, or gate this change on its own green components.
- **PR:** none yet
- **Merge commit:** none yet

## Verification

``` bash
make verify-fast
```
