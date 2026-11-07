---
id: TASK-DK0180
title: "Sketch one section, not the paper"
owner: "Dhruv Khatod"
branch: ""
base: "9d4f2bdcc9c59bf91f897fa7548d92d7826d30b9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

The sketch composes the section the reader is editing and leaves every other
section printing what it prints. A reader asking "what does four pages of Latest
look like" gets four pages of Latest — not a paper that invents stories for every
section and can stop at the page ceiling.

## Non-goals

- Not a change to `fullest`, which keeps every cap and real items.
- Not a change to the ceiling or to `allow_ceiling_loss`.
- Not the scope switch or the ceiling line, which landed in `9d4f2bd`.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the whole-paper compose keeps running, because page letters
  and the contents block need it. Bound the *invention* instead: invent only what
  the named section's allowance needs, so the sample supply cannot inflate the
  rest of the paper.
- **Raw material:** `app.composition.sketch` (`sketch_pool`, `SKETCH_TARGET =
  120`), `ComposeService.plan(sketch=...)`, and the owner's report: the sketch
  composed a paper that stopped at 24 pages with 26 stories left off.
- **Method and tools:** add a `sketch_section` key to the preview request; in
  `plan`, pass it to the sketch pool so the invention is bounded by that
  section's allowance (pages × what a page of that block holds). Every other
  section keeps its real supply and its real caps.
- **Independent proof:** the composer's own numbers. With section A sketched,
  section B's `items_placed` must equal its `today` reading, and the paper must
  be shorter than a whole-paper sketch of the same draft.
- **Rewritten ask:** "Show me the section I am editing with type in it, and do
  not invent the rest of the paper."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Preview request takes `section`; validate it is a key in the draft.
2. `plan(sketch_section=...)` bounds `sketch_pool` to that section's allowance.
3. The pane sends the open section's key with `mode=sketch`.
4. Prove: the neighbouring section's fill is unchanged, and the ceiling note does
   not appear for a section sketch that fits.

## Progress
- 2026-11-07: split out of TASK-DK0179 when the owner asked why a sketch draws
  the whole paper. The scope decision is recorded; the implementation is not
  started.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0047` (the three questions a preview answers) — amend with the scope
  rule: a proof shows the scope of the edit.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- Needs an ADR note: ADR-0047 says the sketch composes "the shape", paper-wide.

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
