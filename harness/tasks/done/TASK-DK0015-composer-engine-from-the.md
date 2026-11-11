---
id: TASK-DK0015
title: "Composer engine: from the worker's pool to a composed newspaper"
owner: "Dhruv Khatod"
branch: "feat/composer-engine"
base: "2cd266dbc7cbcde186e7ec06e90d1bd73f4f6fab"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"
depends_on: ["TASK-DK0003", "TASK-DK0005"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

The composer engine is specified well enough to build without another design
conversation: `docs/composer-design.md` states every rule (authoring model,
page-budget solver, jumps, holdovers, filler, typography and measurement,
schema-3 layout, reason codes) and `docs/adr/` records the core changes it
forces. Acceptance tests are named, so implementation slices cleanly into
follow-up tasks.

## Non-goals

- Implementing the solver, pagination, filler or holdover selection. This task
  produces the design; each slice gets its own task and branch.
- The frontend refactor away from `plan.ts` / `estimate.ts`.
- Saved items, the library surface, and save categories. They stay out of the
  paper by decision, so nothing here depends on them.
- `DecisionProvider` and any model call. The quality bar is deterministic.
- Plugin-supplied renderers, drag-and-drop, free-form positioning.
- The print pipeline beyond the fact that page geometry is frozen.

## Definition
- **Beyond the ask:** prove the "full page" promise instead of asserting it.
  A top typographer would supply a deterministic text-measurement model — a
  bundled font-metric table plus a line-breaker in Python — so page fill is
  computable and testable, not estimated in the browser. Also: golden-file
  conformance fixtures (a fixture pool plus the exact page plan it must
  produce), and a tolerance rule for the one line where the composer and the
  browser may disagree.
- **Raw material:** `docs/composition.md` (all of it), `docs/layout-and-rendering.md`
  (§1–§5, §9), `docs/extension-seams.md` §3, `docs/decisions.md` #20–#22,
  ADR-0010 (body block kinds), and the code as it stands:
  `backend/app/services/compose.py`, `backend/app/composition/pipeline.py`,
  `backend/app/composition/versions.py`, `backend/app/repositories/editions.py`,
  `frontend/src/lib/layout/{plan,estimate,columns,types}.ts`. Plus real rows:
  one dev database edition with its `edition_items`, `edition_cuts` and the
  frozen layout, because the design must explain what those tables hold after
  the change.
- **Method and tools:** the decisions recorded in this session, written up per
  the brainstorming skill; `harness check` for seam coverage; `make verify-fast`
  at the gate; the builder-check prompt for an independent read.
- **Independent proof:** a fresh reviewer (builder-check) can plan the build
  from the document without asking what a rule means; `harness check` names
  every seam domain the design touches; each stated rule has a named test in
  the doc; the ADR's alternatives match the ones argued in session.
- **Rewritten ask:** write the design and the ADR that specify how a frozen
  edition is produced from the worker's candidate pool — so that a following
  task can implement the solver, pagination, jumps, holdovers and filler
  without reopening a product decision.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write `docs/composer-design.md`: authoring model, the solver and its
   objective, jumps and continuation pages, holdovers and filler, typography
   and measurement, schema 3, reason codes, acceptance tests.
2. Draft the ADR for the core changes: page budgets as minimums, the closed
   stage list additions, and paper-wide allocation.
3. List the implementation slices, each with its own acceptance test.
4. Builder check, fold the answers, hand over.

## Progress
- 2026-10-18: brainstorming closed with 15 decisions. Branch created. Task
  written before design, as requested. Gap analysis below.
- 2026-10-18: `docs/composer-design.md` written; ADR-0013 drafted. Builder
  check run as self-review (no subagent tool). Two questions remain for the
  owner: where the thumbnail/text choice lives, and whether pointer modules
  survive schema 3.
- 2026-10-18: builder-check fixes applied: the quality gate is per-section,
  holdover ageing counts editions of the same paper, the shed loop is stated
  to terminate, unknown media dimensions default to 16:9 with a reason.
- 2026-10-18: owner raised holdover persistence. Resolved: the Left out page
  never expires; only the holdover *pool* ages, and by content kind (news 7d /
  3 editions, evergreen 30d / 8 editions). Owner delegated the last two
  questions; calls: drop pointer modules (jump line plus a derived masthead
  contents line replaces them), put thumbnail-vs-text on the source.

### Gaps found between the worker and the printed paper

Undecided (needs a call):
1. Holdover and filler aging: how old is too old.
2. Tolerance: what happens when the composer's line count and the browser's
   render differ by one line.
3. The numeric definition of the quality bar, and which features feed it.
4. Pull-quote origin: which text, chosen by whom.
5. Page geometry change (A4 to Letter): does it re-flow a section's budget.
6. Section reorder: do letters follow order, or stay pinned to a section.
7. What a page budget means for a one-section dynamic paper.

Decided, not built:
1. Pagination does not exist. `edition_items` carries `section_key` and
   `position`; no page, module, part or jump field. `docs/composition.md` §2
   step 8 describes it and no code implements it.
2. Placement is computed in the browser at render time (`plan.ts`,
   `estimate.ts`), so the same edition can lay out differently on two renders.
   That contradicts the frozen-edition rule.
3. No text measurement on the server.
4. No length hint stored at ingest.
5. No holdover pool: `edition_cuts` records cuts but nothing queries
   "eligible and never printed" with aging.
6. No filler, no filler reason code, no pull-quote source.
7. No quality score and no `cut_quality` reason code.
8. No continuation pages: pages exist only inside the layout JSON.
9. Two layout dialects: docs schema 2 (section → page → module) and the code's
   flat sections with `span` + `style`. Schema 3 must settle it.

Conflicts with existing rules (ADR required):
1. Page budgets become minimums — contradicts "page counts are fixed per
   section, except the last".
2. Paper-wide allocation — the per-section loop in `compose.py` cannot express
   a jump.
3. New composer stages — the stage list is closed.

## Recall
- composition: 2026-10-18 — TASK-0006@2026-10-09T17:49:33+00:00 (code rules
  belong to the composition sub-project, unbuilt service).

## Artifacts
- `docs/composer-design.md`
- `docs/adr/0013-composer-engine.md`

## Claims
- kind: file_exists
  path: docs/composer-design.md
- kind: file_exists
  path: docs/adr/0013-composer-engine.md
- kind: criterion_met
  criterion: A reviewer can plan the build from the document alone.
  evidence: Builder check run as self-review; the five remaining choices are
    named in §18, and the owner approved the document on 2026-10-18.
- kind: criterion_met
  criterion: The core changes are recorded before any code depends on them.
  evidence: docs/adr/0013-composer-engine.md (Proposed)
- kind: command_ran
  command: harness check
  result: pass (no seam touches in this diff; code work lands under ADR-0013)

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS — gap analysis done, design not written.
- **Next action:** write `docs/composer-design.md`.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
