---
id: TASK-DK0072
title: "The composer's page is one cursor, and its overflow cuts by name"
owner: "Dhruv Khatod"
branch: ""
base: "42031616c698f5d2507bc565fa5534ddbf1f392d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal

Split the composer into four single-purpose modules (`sheet`, `measure`,
`arrange`, `layout`), with the printed page owned by one immutable cursor, and
fix the four defects the review found in the overflow / ceiling / first-page
region. A busy paper composes to exactly `EDITION_PAGES_MAX` pages, its first
page always prints with the masthead, no two placements share a cell, and every
item that does not reach the paper is cut with a named code
(`cut_moved_for_space`), never in silence.

## Non-goals

- No change to the page contract's numbers (`EDITION_PAGES_MAX = 24`, the band,
the ladder, the measures).
- No new layout *policy*: no filler stage, no shrink-by-priority loop, no
  cross-section jump destination. This task makes today's policy correct and
  affordable; §9/§10 stay unbuilt.
- No reader change: stored placements keep their shape.
- No measurement change: `typography.py` line breaking is not touched.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the review's four defects are symptoms of one cause — page
  state is mutated and rolled back by index, so the ceiling, the page counter and
  the masthead can disagree. The professional fix is to make an illegal page
  state unrepresentable (one immutable cursor minting every ref, one ceiling
  check, no truncation of a mutable list), then prove the four defects gone with
  tests that fail on the old code.
- **Raw material:** `/tmp/repro_composer.py` (four reproductions A–D, run with
  `uv run python`); `backend/app/composition/layout.py` (`_place_story` ceiling
  guard, `_drain_parts`, `_start_section`, `solve`);
  `backend/app/composition/page_contract.py` (`EDITION_PAGES_MAX`,
  `FURNITURE_ROWS_MAX`, `_check_furniture`, `_check_page_budget`);
  `docs/composer-design.md` §5.1/§8/§9/§16; `docs/page-contract.md` §1 furniture;
  `harness/tasks/active/TASK-DK0069-edition-composer-overflowed-the.md` (the
  incomplete fix this task supersedes).
- **Method and tools:** TDD — a failing regression test per defect before the
  fix; `uv run pytest` for the backend suite; a benchmark script
  (`/tmp/perf_composer.py`) to show the solve no longer re-places the whole
  paper per candidate; `uv run ruff check`, `uv run pyrefly`, `make verify-full`.
- **Independent proof:** (1) each new test raises on the reverted code and
  passes on the fix; (2) the benchmark shows `place()` calls drop from
  6 × sections to 6 per section (whole-paper re-placement gone) and the solve
  time falls; (3) the page-contract conformance check exits 0 on a composed
  24-page paper, and the four reproductions print `A1` with a masthead, no
  overlapping cells, no unrecorded tail, and no `head_rows` violation.
- **Rewritten ask:** reorganise the composer around one page cursor, four
  modules, cut-by-name overflow, and prove the four review defects are gone.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce the four review defects as failing tests (`backend/tests/test_layout_pages.py`):
   first page + masthead, ceiling overlap, silent tail, furniture budget.
2. Extract `sheet.py` — `Cursor`/`Paper`, one ceiling check, page refs minted on
   first placement, the nameplate charged to the first printed page.
3. Extract `measure.py` — rows/runs/plate/reading unit, with a per-solve `Measurer`
   cache keyed by (item, span, role, picture).
4. Extract `arrange.py` — blocks, sections, the layout file, candidates, objective,
   structured `Cut`.
5. Rewrite `layout.py` as the walk: `place_section` carries the paper, `solve`
   scores each candidate on the state it produces, the gate runs once.
6. Map the plan's cuts to `edition_cuts`: `cut_moved_for_space` (with `partial`),
   `cut_unplaceable`; bump `COMPOSER_VERSION` to 7.
7. ADR-0032; amend `docs/composer-design.md` §5.1/§9/§15, `docs/composition.md` §5,
   `docs/page-contract.md` §7.
8. Gate: `make verify-fast`, the backend suite, and the benchmark.

## Progress
- 2026-10-30: Review found four defects (TASK-DK0072 review, reproductions in the
  session): A first page skipped when the opening unit does not fit under the
  nameplate (page numbers shift, no masthead), B the DK0069 ceiling guard resetting
  the block cursor before it fires (overlap → `PageContractError` → no edition),
  C a tail lost at the ceiling with no record, D a page's first placement at row 4
  past the 3-row furniture budget. Decision (product): `cut_moved_for_space` is the
  overflow behaviour ("it did not fit the paper that day"); the ceiling stays 24.
- 2026-10-30: 16 regression tests written first; 14 failed on HEAD (2 guard the
  refactor). Split into `sheet.py`/`measure.py`/`arrange.py` + `layout.py` walk;
  defects A–D fixed by construction rather than patched.
- 2026-10-30: Solution shape changed from "6 × sections whole-paper places" to
  "one walk per section per candidate, carrying the sheet", and measurement is
  cached per solve. Bench (same shapes, same machine): 24 sections / 51 items
  893 ms → 28 ms; 12 sections 240 ms → 16 ms; 5 sections / 345 candidates
  956 ms → 162 ms. Row measurements 48,920 → 3,328.
- 2026-10-30: Full backend suite 973 passed / 6 skipped (pre-existing skips);
  `make verify-full`: fast 741 + slow 334 + vitest 862 + svelte-check 0 errors +
  ruff/pyrefly/lint-imports clean. Playwright: 277 passed, 76 failed — all
  pre-existing on this branch (the diff touches no frontend file; the browser
  suite runs against `frontend/src/lib/server/fixtures.ts`, and the one generated
  placement fixture is byte-identical). Tracked by TASK-PG0008.

## Recall
### 2026-10-30T18:55:24+00:00 composition: RULE-006, INBOX
### 2026-10-30T18:55:27+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
### 2026-10-30T18:55:27+00:00 layout: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0032-the-composers-page-is-one-cursor.md` (Proposed — gated seam,
  needs human review with the code)
- `backend/app/composition/sheet.py`, `measure.py`, `arrange.py`, `layout.py`
- `backend/tests/test_layout_pages.py` (16 tests), `backend/tests/test_compose_service.py`
  (+1 service test for `cut_moved_for_space`)
- docs amended: `docs/composer-design.md` §5.1/§9/§15, `docs/composition.md` §5,
  `docs/page-contract.md` §7

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (ruff, pyrefly, lint-imports, 741 fast tests, svelte-check 0 errors)
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass (973 passed, 6 pre-existing skips)
- kind: gate_passed
  gate: make verify-full
  result: fast + slow + vitest (862) pass; Playwright 277 passed / 76 failed, all
    pre-existing and outside this diff (no frontend file changed)
- kind: criterion_met
  criterion: A busy paper composes to exactly EDITION_PAGES_MAX pages and its first
    page always prints with the masthead.
  evidence: test_the_paper_starts_on_page_one_with_its_masthead (8 shapes),
    test_page_refs_are_contiguous_from_a1, test_the_ceiling_cuts_instead_of_stacking_placements
- kind: criterion_met
  criterion: No two placements share a cell; every unplaced item is cut by name.
  evidence: test_the_ceiling_cuts_instead_of_stacking_placements,
    test_an_overflowing_item_is_cut_moved_for_space,
    test_an_item_the_paper_has_no_room_for_is_cut_moved_for_space (compose service)
- kind: criterion_met
  criterion: Four modules; the page owned by one cursor.
  evidence: sheet.py (426) / measure.py (684) / arrange.py (362) / layout.py (890); layout.py was 1914 lines
- kind: criterion_met
  criterion: The solve no longer re-places the whole paper per candidate.
  evidence: bench — 24 sections 893 ms -> 28 ms; 345 candidates 956 ms -> 162 ms

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Code, tests, ADR-0032 (Proposed) and the
  doc amendments are in the working tree; the gated seam needs human review with
  the code (ADR), as `harness.toml` requires.
- **Next action:** Review ADR-0032 and the four modules; then open the PR.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
