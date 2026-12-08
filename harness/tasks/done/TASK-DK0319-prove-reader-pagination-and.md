---
id: TASK-DK0319
title: "Prove reader pagination and column continuity"
owner: "Dhruv Khatod"
branch: ""
base: "4f2979c8fdef490324e6fed04a67ea3f3f591109"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Audit pagination evidence and add independent tests for reader-visible continuity and column use. Record the tests' scope and the proof that they detect a real failure.

## Non-goals

Do not change production composition policy or overlapping DK0317 implementation. Do not claim a complete composer audit.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Focus on pagination first; the real reader is the consumer. DK0317 is concurrently fixing the page-four defect.
- **Questions asked:** The owner selected pagination first over a whole-composer audit or audit only.
- **Beyond the ask:** Protect both the full-page case and a legitimate short ending with independent reader evidence.
- **Raw material:** The reader, browser line fragments, frozen material, pagination plans, existing tests, and task DK0317.
- **Method and tools:** Inventory existing tests, select a non-overlapping falsifier, reproduce the red, and use repository test tools.
- **Independent proof:** A known-bad page fails and a legitimate short page passes, with reader-rendered evidence bound to its input.
- **Rewritten ask:** Build the smallest missing pagination tests that detect poor column use and lost or reordered content in the actual reader without imposing arbitrary page fullness.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The reader sees complete text, in order, within the page and column geometry.
- **Plausible failure:** A green plan or page-box test masks a nearly empty second column or missing and duplicated content.
- **Falsifier:** A reader-level independent fixture must catch underfilled continuation or lost text, while an exhausted final page remains valid.

## Plan
1. Inspect current test coverage and concurrent work.
2. Choose independent falsifiers and reproduce a failing case.
3. Add targeted tests and run the relevant gates.

## Progress
- 2026-11-11: Owner selected pagination-first test work; DK0317 overlaps the current column fix.
- 2026-11-11: Added a deterministic adapter continuity test. Its split-paragraph case fails because the adapter emits the full paragraph twice; the unsplit control passes. The development reader also rendered the same split paragraph twice.

## Recall
### 2026-11-11T16:34:56+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/layout/planContinuity.test.ts` — deterministic continuation fixture and positive control.
- Browser: `/workbench/plan?snapshot=long-read&shape=a4` on an isolated development server.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The reader adapter must not duplicate a split paragraph. | `cd frontend && npm run test:unit -- --run src/lib/layout/planContinuity.test.ts` | One positive control passed and the split-paragraph test failed with the full paragraph twice. | The test checks adapter output, not browser clipping or pagination quality. |
| The real development reader repeats a split paragraph in this local plan. | Isolated Chromium at `/workbench/plan?snapshot=long-read&shape=a4` | Two visible paragraphs begin `Events like this` on consecutive pages. | The local plan is mutable and this is not a bound production edition. |
| The frontend typecheck passes on this revision. | `cd frontend && npm run check` | Zero errors and zero warnings. | Does not validate reader pagination. |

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
- The new continuity test is intentionally red: the adapter discards split-part data. A coordinated fix is required before the test and full gate can pass.
- DK0317 and DK0318 are active on measured column capacity and binding; do not duplicate their implementation.

## Terminal Status
- **Current state:** In progress; the independent continuity test exposed a reader handoff defect.
- **Next action:** Coordinate a fix for split paragraphs, rerun the test, and complete reader-facing column and full-gate verification after DK0317 and DK0318.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
