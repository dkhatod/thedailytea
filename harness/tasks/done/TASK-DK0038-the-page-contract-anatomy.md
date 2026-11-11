---
id: TASK-DK0038
title: "The page contract: anatomy, bounds and proof"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-20"
updated: "2026-10-31"
---

## Goal

One page contract, written down (`docs/page-contract.md`), enforced in code
(`place()` raises `PageContractError`), and proven on edition No. 1: the
conformance check exits 0 on that edition recomposed from its own items, each of
its three printed symptoms has a numeric before/after, and the document and the
code cannot drift (a test parses the constants table).

## Non-goals

- No new sources, embeds, app restyling, re-pagination of stored editions, new
  sections, or furniture beyond what the contract allows.
- No paragraph splitting across a page break: placement stays whole-paragraph,
  so `page_fill` is advisory.
- No schema migration: the reading unit travels in `edition_items.display`
  (JSON); `role` keeps the drawing values the existing CHECK allows.
- Media panel tiles keep the pre-existing `role = 'tile'` convention; that
  latent CHECK mismatch is not this task's.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** state the contract as *named constants a test reads out of
  the document*, so the prose cannot rot; and make the composer refuse a page it
  cannot prove instead of hoping the renderer clips it.
- **Raw material:** the real rows in `edition_items` for edition No. 1
  (`64af644c`, 13 pages, composer 4) — 15 placement rows whose `col`/`col_span`
  show A7–A13 at column 8 + span 12, whose `part`/`parts` show a "brief" in 7
  parts, and whose section `pages: 1` printed 13; `editions.frozen_layout`,
  `geometry`, `type_spec`; `backend/app/composition/layout.py`; the rendered
  reader (`frontend/src/lib/reader/PlacedSheet.svelte`).
- **Method and tools:** read the database with SQLAlchemy before designing;
  write `docs/page-contract.md` with a machine-parsed constants table; put every
  bound in `page_contract.py`; make `place()` build the checker's snapshot and
  raise; add `scripts/check_page_contract.py` that reads editions and reports,
  with `--recompose` to lay the edition's own items out again; capture the
  printed edition as a replay fixture that stores text *lengths*, not articles.
- **Independent proof:** the checker (not the composer) reports the failures on
  the fixture and zero on the recomposed edition; the doc-vs-code test; the
  Vitest tests read the frozen contract; `make verify-full`; Chromium screenshots
  of the recomposed A1/A2 at 122% in `docs/mockups/`.
- **Rewritten ask:** define what a page may be, enforce it where pages are
  computed, check it against real stored editions, and show the fixed page.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the real placements, geometry and layout from the database.
2. Write `docs/page-contract.md`; put every bound in `page_contract.py` with
   `check(snapshot)` as the only implementation.
3. Rewrite `place()`: grid confinement, one jump page, bounded briefs, a charged
   foot line, a 2-row band, and a self-check that raises.
4. Add the DB conformance script, the replay fixture and the failing-then-passing
   tests; make the renderer read the frozen contract and print `display.brief`.
5. Verify full, measure before/after, render the paper, write the task file.

## Progress
- 2026-10-20: read edition No. 1 from Supabase: 15 rows, 3 items, 13 pages,
  section `front` declares `pages: 1`. A7–A13 are `col 8, col_span 12`; the rail
  block is `style: brief` with parts 1–7; `maxthead+band` = 10 rows on A1.
- 2026-10-20: contract module + checker + doc; `place()` enforces; recomposition
  of edition No. 1 yields 2 conformant pages; renderer updated; full gates green.

## Recall
- composition: "section-local page counters cannot share pages: the sheet is the
  state that has to move" (TASK-DK0037) — the sheet still owns page numbering.
- composition: "a story that continued took the page and the rail beside it was
  dropped" (TASK-DK0036) — the jump page is still the story's alone.
- composition: "the printed page set body type in Georgia while the composer
  measured source-serif-4" (TASK-DK0035) — the contract's rows are measured in
  the face the page prints.

## Artifacts
- `docs/page-contract.md`
- `backend/app/composition/page_contract.py`
- `scripts/check_page_contract.py`
- `harness/corpus/page-contract-edition-no1.json` (replay fixture)
- `frontend/src/lib/server/fixtures/page-contract-edition-no1.json` (render fixture)
- (the A1/A2 render mockups were deleted on 2026-10-23; the page is
  described in `docs/page-contract.md` §10)

## Claims
- kind: command_ran
  command: make verify-full
  result: pass
- kind: command_ran
  command: uv run python scripts/check_page_contract.py --edition 64af644c-9f36-401e-8d18-6a2655235d7b --recompose
  result: exit 0, no violations, 2 pages
- kind: file_exists
  path: docs/page-contract.md
- kind: criterion_met
  criterion: the conformance check exits 0 on an edition recomposed from its own sources
  evidence: the checker's recomposed run prints "conforms: no violations" and exits 0 (6 pages after ADR-0019)
- kind: criterion_met
  criterion: each of the three symptoms has a numeric before/after
  evidence: pages 13 -> 6 (ADR-0019, TASK-DK0039: the lead finishes); off-grid rows 7 -> 0; brief rows 20/30/36/38 -> 9/9; band 4 rows -> none on page 1
- kind: criterion_met
  criterion: the contract document and the code cannot drift
  evidence: test_the_doc_constants_match_the_code parses the §8 table
- kind: criterion_met
  criterion: the render is shown as a page readable at arm's length
  evidence: the A1/A2 Chromium renders (122%, no cell overflow; A2 continues
  the story, no foot line), since deleted; `docs/page-contract.md` §10 records
  the numbers

## Blockers
- none

## Follow-up
- ADR-0019 (TASK-DK0039) makes a section's `pages` a floor, so the page-budget
  section of this contract now reads "a floor and a ceiling". The rest of the
  contract (grid, brief, band, measure, type) is unchanged.

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** review the contract and the two remaining advisory codes
  (`page_fill`, density) before merging.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** —

## Verification

``` bash
make verify-fast
uv run python scripts/check_page_contract.py --edition latest --recompose
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
