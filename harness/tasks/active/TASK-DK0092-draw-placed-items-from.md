---
id: TASK-DK0092
title: "Draw placed items from facets"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0091"]        # needs the facet record and the look registry
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Make the frontend draw a placed item from facets, not from the raw payload.
`Story` and `Brief` are the only looks in this task. Add a parity test that the
backend look names and the frontend look names are the same set, so a look can
never exist on one side only.

Done means: the reader page renders from facets, and nothing visible changes.
The screenshots are identical.

Design: `docs/looks-and-arrangement-design.md` §4, §5.1, §5.2, §12, §14. This
task is T2 of that design's main track.

## Non-goals

- No new look component. `line`, `row`, `tile` and `agenda` are
  TASK-DK0093.
- No look menu, no width control and no layout change. That is TASK-DK0094.
- No change to the composer, the measure step or the layout format.
- No restyle. This task moves the data source, not the design.

## Definition

- **Beyond the ask:** one component boundary per look, so TASK-DK0093 adds a
  file and a registry row and nothing else. No look component reads an item
  payload directly: the type of the prop makes that impossible. Keep each
  component free of layout maths; it draws what it is given.
- **Raw material:** `docs/looks-and-arrangement-design.md` §5 and §12;
  `frontend/src/lib/reader/PlacedSheet.svelte` and the look components beside
  it; `docs/page-contract.md`; today's render snapshots.
- **Method and tools:** read the Svelte docs through the svelte MCP server
  before editing a component. Svelte 5 runes, typed props. Vitest render tests
  against the existing snapshots. One registry module for look names, generated
  from or checked against the backend list.
- **Independent proof:** the parity test fails if a look name is added on one
  side only. Render tests must pass against the unchanged snapshots, which
  shows no visual change. `make verify-full` covers `svelte-check`, Vitest and
  Playwright.
- **Rewritten ask:** "Feed the reader's look components from facets instead of
  raw payload, prove the two look lists match, and change nothing on screen."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain frontend --domain rendering --for TASK-DK0092`.
   Read `PlacedSheet.svelte` and its callers first.
2. Look registry on the frontend, plus `looks.parity.test.ts`.
3. Move `Story` to facet props. Render test against today's snapshot.
4. Move `Brief` to facet props. Render test against today's snapshot.
5. `harness task update TASK-DK0092 --status READY_FOR_REVIEW --full`.

## Progress
- 2026-11-01: task created from `docs/looks-and-arrangement-design.md` §15 T2.

## Recall
<!-- `harness recall --domain D --for TASK-DK0092` appends one `### ` line per domain. -->

## Artifacts
- none yet

## Claims
<!-- Fill at READY_FOR_REVIEW. Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- none yet

## Blockers
- none

## Terminal Status
- **Current state:** not started
- **Next action:** step 1 of the Plan
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
