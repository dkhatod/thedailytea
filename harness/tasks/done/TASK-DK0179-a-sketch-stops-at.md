---
id: TASK-DK0179
title: "A sketch stops at the ceiling instead of being refused"
owner: "Dhruv Khatod"
branch: ""
base: "ee133576714c6e9de9013c910ea4aab6f9777b22"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

A preview sketch that asks for more pages than the paper's ceiling composes and
reports the shortfall, instead of failing with `edition_page_limit`. A paper that
prints still refuses the same loss.

## Non-goals

- Not a change to the ceiling itself (`EDITION_PAGES_MAX`, ADR-0051's rule).
- Not a section-scoped sketch (the mode still composes the whole paper).
- Not a change to `fullest`: it keeps every cap and the page budget, so it
  reaches the ceiling only when a real paper would.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** report the shortfall instead of only tolerating it. The
  pane says how many pages the sections asked for, how many the paper holds, and
  how many stories the last page left off — the numbers that tell a reader which
  knob to turn.
- **Raw material:** the owner's own refusal ("This paper exceeds the page limit.
  Reduce the number of stories and try again.") on a paper whose sources could
  not fill their allowance; `backend/app/composition/plan.py` `_require_complete`;
  `app.composition.sketch` (`SKETCH_TARGET = 120`).
- **Method and tools:** thread one keyword (`allow_ceiling_loss`) from
  `ComposeService.plan` through `solve`, `place`, `recover`,
  `release_duplicates` and `refresh`; default it to a refusal; set it only for a
  sketch. Prove it with a fixture whose allowance exceeds 24 pages.
- **Independent proof:** the composer itself. The old behaviour raised on that
  fixture; the test asserts `page_count == EDITION_PAGES_MAX` and
  `ceiling_cuts > 0`, numbers the solver produced, not ones the test wrote.
- **Rewritten ask:** "Make a sketch stop at the ceiling and say what it left
  off, and keep the refusal for the edition that prints."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Thread `allow_ceiling_loss` through the composition entry points, default off.
2. Set it for a sketch in `ComposeService.plan`; count ceiling cuts on `Composed`.
3. Send `page_ceiling` and `ceiling_cuts` in the preview response; regenerate
   the contract.
4. Restore the sketch affordance for an empty drawing, with a note that names
   the shortfall.
5. Prove both halves: the sketch draws, the printing paper refuses.

## Progress
- 2026-11-07: the refusal was in `_require_complete`, called from `place` and
  `solve`, and by three follow-up solvers. One keyword, defaulted to the old
  refusal, let the shape through without weakening ADR-0051.
- 2026-11-07: a real breach needs supply the old fixture did not have: the sketch
  invents up to `SKETCH_TARGET` (120) copies of the pool, so the fixture uses a
  `story` look and a 30-page allowance to reach the 24-page ceiling. Measured:
  24 pages, 26 stories left off.

## Recall
### 2026-11-07T23:02:47+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/composition/plan.py` — `allow_ceiling_loss` on `solve`/`place`, and
  the one place the refusal lives (`_require_complete`).
- `backend/app/composition/{recovery,release,contents}.py` — the same keyword,
  so a shape never raises in a follow-up solve.
- `backend/app/services/compose.py` — `allow_ceiling_loss=sketch`, and
  `Composed.ceiling_cuts`.
- `backend/app/schemas/editions.py`, `backend/app/api/v1/editions.py`,
  `openapi.json`, `frontend/src/lib/api/generated/client.ts` — the report.
- `frontend/src/lib/settings/fill.ts` — `sketchNote`, `pagesAsked`.
- `backend/tests/test_edition_preview_modes.py` — both halves.

## Claims
- kind: gate_passed
  what: make verify-fast
  result: exit 0 (1226 backend tests, Pyrefly 0, svelte-check 0/0)
- kind: command_ran
  what: uv run pytest backend/tests/test_edition_preview_modes.py
  result: 10 passed
- kind: command_ran
  what: uv run pytest backend/tests
  result: 1606 passed, 6 skipped
- kind: criterion_met
  what: a sketch whose allowance exceeds the ceiling draws 24 pages and reports 26 stories left off
  evidence: test_a_sketch_stops_at_the_ceiling_instead_of_being_refused
- kind: criterion_met
  what: a paper that prints still refuses the same loss
  evidence: test_a_paper_that_prints_still_refuses_a_ceiling_loss
- kind: criterion_met
  what: the pane names the shortfall in pages and stories
  evidence: sketchNote tests in frontend/src/lib/settings/fill.test.tsommand_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** open the PR with the settings-pane work it unblocks
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
