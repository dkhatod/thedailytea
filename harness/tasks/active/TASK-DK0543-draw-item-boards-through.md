---
id: TASK-DK0543
title: "Draw item boards through composition"
owner: "Dhruv Khatod"
branch: ""
base: "710ebc68680996a450ce4ba4e2459019c23af96e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-03"
updated: "2026-12-03"
---

## Goal

Render item-shaped material through the composition path and prove a method board reaches the real page without changing entry-shaped pages.

## Non-goals

Do not redesign the watching path, force images to fit, or add a source-specific route.

## Definition

- **Assumptions and readings:** GAP-10 describes the missing item scope. Keep entry scenes intact and add item scope beside them.
- **Questions asked:** The owner approved parallel item scope and delegated technical decisions. No further decision is needed to investigate this seam.
- **Beyond the ask:** Preserve existing pages and make the same mechanism usable by another desk through data alone.
- **Raw material:** GAP-10, ADR-0134, the composition and shape renderers, and real typed item facts.
- **Method and tools:** Trace admission and rendering, write a failing end-to-end test, implement the smallest typed seam, and run focused checks.
- **Independent proof:** A real composition prints multiple item pictures and titles; entry-based tests remain unchanged.
- **Rewritten ask:** Let a data-selected board negotiate and print item facts on an actual page without changing entry-based compositions.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The edition composition renderer draws item-shaped boards.
- **Plausible failure:** A block-only test passes while admission still falls back to the old page, or entry-based pages change.
- **Falsifier:** An end-to-end method edition must contain multiple correctly paired pictures and titles, and entry composition regression tests must pass.

## Plan
1. Move the book's page-reference helpers into `flow/book_navigation.py`; the 699-line book must not grow past its ceiling.
2. Draw item scenes in `flow/composition_items.py` before contents and More, without changing the entry renderer. Preserve every item or keep the original desk.
3. Check the real consumer, pagination, item links, and entry regressions; record remaining risks.

## Progress
- 2026-12-03: Owner approved additive item scope and delegated technical choices.
- 2026-12-03: Replaced the GAP-10 negative pin with a real-page falsifier. `cd backend && uv run pytest tests/test_curated_board_route.py -k method_shaped_day -q --tb=short` fails: the page has one picture height (484 px), not shelf bands.

- 2026-12-03: An incomplete implementation reached furniture and raised `KeyError: credit_size`. Its production changes were reverted; a WIP patch is at `/tmp/thedailytea-task-dk0543-wip.patch`. The regression run overlapped that implementation and cannot establish a clean baseline.

- 2026-12-03: A five-item end-to-end fixture now includes a full feature so briefing caps do not silently send four items to More. The test checks continuation, item ownership, title/picture pairing, and contents page references.
- 2026-12-03: An item-scope prototype printed five items across three pages, but the contents still pointed to the previous page numbers. The book builds navigation and More before late composition. The prototype was reverted and saved at `/tmp/thedailytea-task-dk0543-scope-wip.patch`; it must not ship in that form.
- 2026-12-03: Focused baseline: 39 passed with the integration falsifier deselected; the falsifier fails on the existing page, which prints two of five pictures. Pyrefly: 0 errors after correcting four test annotations.

- 2026-12-03: Item scenes now compose before contents and More. A five-item day prints all five with matching titles and pictures, correct item ownership, continuation and contents references; a missing image preserves the original desk. A second desk and shape consume the same board from style rows.
- 2026-12-03: Focused selection: 64 passed. Pyrefly reports zero errors; import-linter kept 13 contracts. A separate historical frozen-page oracle failed on two corpus nights; its digest predates this work and needs an unchanged-baseline comparison. On both actual corpus plans, the new early item pass returned the input page unchanged and no findings; their routes were `news.front` and `anime.grid`. This narrows but does not replace a full baseline comparison. `make check-sizes` reports five unchanged files over their recorded budgets.

## Recall
### 2026-12-03T22:28:13+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/curated/flow/composition_items.py`: item composition before navigation.
- `backend/app/curated/flow/book_navigation.py`: extracted page-reference helpers.
- `backend/tests/test_curated_board_route.py`: real-page, navigation, continuation, fallback.
- `backend/tests/test_curated_board_second_consumer.py`: second desk and shape from data.
- `docs/adr/0134-a-stated-topic-claims-a-section-and-breadth-prices-a-story.md`: item-board evidence and limits.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A reader gets five linked items across board pages and correct contents references | `cd backend && uv run pytest tests/test_curated_board_route.py -k method_shaped_day -q` | pass | Browser interaction and visual review |
| Another desk and shape use the board from data | `cd backend && uv run pytest tests/test_curated_board_second_consumer.py -q` | pass | All possible desk shapes and items |
| Existing composition examples remain usable | `cd backend && uv run pytest tests/test_curated_page_compositions.py -k second_consumer -q` | pass | Frozen non-watching-page oracle failed and needs a same-baseline comparison |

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
- The historical non-watching-page oracle fails against its frozen digest. It has not been compared against this checkout without the change.
- `make check-sizes` fails on five unchanged files. Do not raise their budgets.
- The real reader has not been reviewed at 100%; mixed-shape desks and missing pictures retain the original format.

## Terminal Status
- **Current state:** In progress; the targeted integration passes, but the frozen-page oracle and size gate are unresolved.
- **Next action:** Compare the frozen-page failure with an unchanged baseline; review the actual reader and complete the gate before claiming readiness.
- **PR:**
- **Merge commit:**

## Verification

Targeted tests and static checks only; the owner asked not to run `make verify-fast`.
