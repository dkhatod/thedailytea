---
id: TASK-DK0039
title: "A section finishes its stories"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0038"]        # e.g. ["TASK-041"]
created: "2026-10-20"
updated: "2026-10-31"
---

## Goal

A section's declared `pages` is a floor, not a ceiling (ADR-0019): the composer
grows a section until every story it holds has finished, and the only hard bound
is the edition's 24-page ceiling. No "to be continued in your reader" on a
healthy paper. The brief stays a bounded sneak peek.

## Non-goals

- No per-paper "compact vs full" switch. The content decides; a fixed page count
  is a later, separate decision (a stated per-section cap).
- No change to the brief, grid, band, measure or type bounds from TASK-DK0038.
- No re-pagination of stored editions: they render from their frozen placements.
- No new furniture, no schema migration.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** name the *paper's* finiteness as the bound (a page
  ceiling), so "finite" survives a content-driven page count; and prove that a
  story which needs six pages lands on six pages with no cut, not that a cut is
  merely hidden.
- **Raw material:** edition No. 1 (`64af644c`) recomposed under TASK-DK0038:
  the lead needs 5–6 A4 pages at full width; the two briefs are 9 rows each.
  `backend/app/composition/layout.py` (`page_budget_spent`, the deferred drain),
  `backend/app/composition/page_contract.py` (the budget rules),
  `docs/page-contract.md` §3–§4, `docs/composer-design.md` §5.1.
- **Method and tools:** make the ceiling the paper's, not the section's; keep
  the foot line for the ceiling only; recompose edition No. 1 and audit the
  browser DOM for cell overflow; update the contract doc's constants table so
  the doc/code test still passes; draft ADR-0019.
- **Independent proof:** the conformance check exits 0 on the recomposed edition
  with 6 pages and 8 placements; Chromium shows 0 overflow on all 8 cells and
  no foot line; `make verify-full`.
- **Rewritten ask:** let a story end inside the paper by spending pages on it,
  bound the paper instead of the section, and show the six-page edition.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Draft ADR-0019 (a section finishes its stories).
2. Move the bound from the section to the paper: `EDITION_PAGES_MAX`, drop
   `SECTION_JUMP_PAGES`/`CONTINUATION_PAGES_MAX`, keep the foot for the ceiling.
3. Update the contract document and constants table; update the checker.
4. Prove: recompose edition No. 1 (6 pages, no cut), browser audit, screenshots.
5. Verify full, capture, terminal status.

## Progress
- 2026-10-20: the lead needs 6 pages at full width; recomposition gives
  A1 (lead + 2 briefs) then A2–A6 the lead's continuation, no `truncated`.
- 2026-10-20: found a renderer drift while proving it: `textColumns` was gated
  on `composerVersion === '4'`, so a composer-5 edition set one column where
  the composer measured two. The threshold is now frozen in
  `geometry.contract.text_columns_min_span` and the renderer reads it.

## Recall
- composition: "a story that continued took the page and the rail beside it was
  dropped" (TASK-DK0036) — the jump page stays the story's alone.
- composition: "section-local page counters cannot share pages" (TASK-DK0037) —
  the sheet still owns numbering, now across six pages.
- layout: the reader's column count must come from the frozen contract, not a
  composer-version guess (found in this task).

## Artifacts
- `docs/adr/0019-a-section-finishes-its-stories.md`
- `docs/page-contract.md` §3–§4, §8 (constants), §10 (numbers)
- `backend/app/composition/page_contract.py` (`EDITION_PAGES_MAX`)
- `backend/app/composition/layout.py` (the drain grows; ceiling-only foot)
- `frontend/src/lib/layout/page.ts` (`textColumnsFor`, contract threshold)
- (the A1/A2 render mockups were deleted on 2026-10-23; the paper is
  described in `docs/page-contract.md` §10)

## Claims
- kind: command_ran
  command: make verify-full
  result: pass
- kind: command_ran
  command: uv run python scripts/check_page_contract.py --edition 64af644c-9f36-401e-8d18-6a2655235d7b --recompose
  result: exit 0, 6 pages, 8 placements, no violations, no truncated part
- kind: criterion_met
  criterion: a story that does not fit its section's declared pages prints in full
  evidence: the lead's parts run A1–A6; no placement carries `display.truncated`
- kind: criterion_met
  criterion: the paper stays finite
  evidence: EDITION_PAGES_MAX = 24 is the only page bound; the checker reports edition_page_ceiling
- kind: criterion_met
  criterion: the render finishes the story with no foot line
  evidence: Chromium audit: 6 sheets, 0 foot lines, 0 cell overflow on 8 placements

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** accept ADR-0019, then decide whether a per-section page *cap*
  is ever wanted (it would need a stated cut reason).
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** —

## Verification

``` bash
make verify-fast
uv run python scripts/check_page_contract.py --edition latest --recompose
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
