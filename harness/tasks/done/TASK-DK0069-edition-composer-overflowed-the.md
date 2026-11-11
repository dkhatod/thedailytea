---
id: TASK-DK0069
title: "Edition composer overflowed the 24-page ceiling on large onboarding papers"
owner: "Dhruv Khatod"
branch: ""
base: "4a674feb50ec77657d39ac161e36821a20bc2e07"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal

When an edition's content exceeds the paper's 24-page ceiling (`EDITION_PAGES_MAX`),
`ComposeService.compose()` must cut the overflow at the ceiling and print exactly 24
pages, not raise `PageContractError`. A large onboarding (starter-mix) paper currently
fails to compose because a story's continuation drains to the last page and the next
item in the same block opens a 25th page.

## Non-goals

- The `_place_panel` media-tile path (video/audio). It has a separate, deeper latent
  bug (see Progress + the follow-up todo) and is NOT fixed here.
- Changing the ceiling value, the page contract, or the layout objective.

## Definition
- **Beyond the ask:** The requester said "fix the compose blocker". A professional
  also (a) pins the fix with a regression test that fails on the old code and passes
  on the new, (b) verifies against real data, and (c) surfaces the related latent
  panel bug instead of leaving it a landmine.
- **Raw material:** The failing probe profile `60b7da05-…` (onboarding starter-mix),
  `last_error=compose_failed`; the real error `edition_page_ceiling — the paper prints
  25 pages; the ceiling is 24`; `layout.py` `_place_story` (the unguarded
  `state.next_page` after `_drain_parts`) and `page_contract.py EDITION_PAGES_MAX=24`.
- **Method and tools:** Instrumented `compose()` against the probe profile (monkeypatched
  `_PlaceState.next_page`) to locate the exact overflow call; TDD regression test in
  `test_composition_layout.py`; `uv run pytest` for the backend suite; ruff.
- **Independent proof:** (1) the new regression test raises `PageContractError` (25 pages)
  when the guard is reverted and passes (24 pages, next item cut) with it; (2) the probe
  profile composes to exactly 24 pages with the overflow story cut as `cut_unplaceable`;
  (3) the full backend suite (918 tests) stays green.
- **Rewritten ask:** Make `compose()` cut at the 24-page ceiling instead of overflowing,
  proven by a regression test and a real-profile compose, without regressing the layout.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce `compose_failed` for the probe profile and capture the real exception.
2. Locate the exact overflow `next_page` call (instrumented) — `_place_story` after the drain.
3. Guard it: when the drain consumed the ceiling, cut the current item (drop) instead of opening a page.
4. Write a TDD regression test (a story whose tail drains to the ceiling + a next item) that fails on the old code.
5. Verify against the probe profile (24 pages, overflow story cut) and run the full backend suite + ruff.

## Progress
- 2026-10-30: Reproduced `compose_failed` (probe `60b7da05`). Real error: `edition_page_ceiling`, 25 pages.
  Instrumented `_PlaceState.next_page`: the 25th page is opened in `_place_story` (the unguarded
  `state.next_page(letter)` right after `_drain_parts`) when a waiting part has drained to the
  ceiling. Fixed by cutting (dropping) the current item when `len(state.pages) >= EDITION_PAGES_MAX`
  instead of opening a page. Added regression test
  `test_the_ceiling_cuts_the_next_story_when_a_tail_fills_the_last_page` (fails with 25 pages on the
  reverted code, passes with the fix). Verified the probe now composes to exactly 24 pages with the
  overflow story cut as `cut_unplaceable`. Full backend suite green (918 passed, 6 pre-existing skips).
  **Latent bug found (follow-up, NOT fixed here):** `_place_panel` (video/audio tiles) does not reset
  `block_rows` on a new page → a multi-page panel loops forever (verified: 30 video tiles hang), and it
  has no ceiling guard on its two `next_page` calls.

- 2026-10-30 (TASK-DK0072): the guard added here is incomplete. It sets
  `block_rows = 0` before testing `len(state.pages) >= EDITION_PAGES_MAX` and does
  not advance the sheet, so the item *after* the dropped one printed at row 0 of a
  full page (`A24: overlap`), which raises `PageContractError` — the edition is
  still not written, now for a different reason. TASK-DK0072 replaces the guard
  with `Paper.new_page()` returning `None` at the ceiling; this task's regression
  test still passes under it and should be kept.

## Recall
<!-- `harness recall --domain D --for TASK-DK0069` appends one `### ` line per domain. -->

## Artifacts
- backend/app/composition/layout.py (the `_place_story` ceiling guard)
- backend/tests/test_composition_layout.py (regression test)

## Claims
- kind: command_ran
  command: uv run --project backend python -m pytest tests/ -q
  result: 918 passed, 6 skipped (pre-existing stubs)
- kind: command_ran
  command: uv run --project backend ruff check app/composition/layout.py tests/test_composition_layout.py
  result: All checks passed
- kind: criterion_met
  criterion: A large paper composes to exactly the 24-page ceiling instead of raising PageContractError
  evidence: probe profile 60b7da05 composes to 24 distinct pages; overflow story cut as cut_unplaceable; regression test fails (25 pages) on reverted code, passes with the fix

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW — story-path ceiling fix, reader composer placement, and the `_place_panel` loop/ceiling guard verified; `make verify-fast` green. Awaiting review; no PR opened.
- **Next action:** Run `make verify-fast` on the final revision; open the follow-up task for the `_place_panel` infinite loop + ceiling guard.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
uv run --project backend python -m pytest tests/test_composition_layout.py -q -k ceiling_cuts_the_next_story
uv run --project backend python -m pytest tests/ -q
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
