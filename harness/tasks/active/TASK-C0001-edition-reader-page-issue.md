---
id: TASK-C0001
title: "edition reader page (issue 18)"
owner: "CBSimmons5"
branch: "ISSUE#18"
base: "a0e9a36"        # HEAD of feat/compose-edition (PR #28) this branch is stacked on
status: IN_PROGRESS
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-12"
updated: "2026-10-13"
---

## Goal

A signed-in user opens `/papers/{profile_id}/editions/{number}` and reads their
edition as a panelled broadsheet: full story text in place, no links out, and
a story zooms to fill the screen from a URL fragment. The page reads Dhruv's
edition endpoints (PR #28) and renders without JavaScript.

## Non-goals

Generation (#24), ingestion (#10), the trigger endpoint (#15), history (#21),
and full article text in the API (#30). Pages and spreads are a later issue.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Layout logic and the API-to-page adapter, with unit tests.
2. Item renderers, keyed by type, with a generic fallback.
3. Page components: masthead, sections, zoomable stories, end of edition.
4. Route wired to the real endpoints; sample editions for design and e2e.

## Progress
- 2026-10-13: Built against PR #28. Verified end to end locally: real signup,
  seeded paper, compose job through the worker, edition rendered in the page.
  The worker failed every job with `bad_payload` (`json.loads` on a dict);
  patched temporarily to verify, reverted, reported. Generated client has no
  edition response types (routes return a raw JSONResponse), so
  `lib/api/editions.ts` mirrors the Pydantic models by hand.
- 2026-10-13: Full article text is not in the API; filed #30.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Issue #30 (full article text in the API)
- Code: `frontend/src/lib/layout/`, `frontend/src/lib/renderers/`,
  `frontend/src/lib/server/editions.ts`, `frontend/src/routes/papers/`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: frontend/src/lib/server/editions.ts
- kind: criterion_met
  criterion: the page renders a real generated edition
  evidence: local run, edition 1 (6 items) loaded at /papers/{id}/editions/1

## Blockers
- none

## Terminal Status
- **Current state:** implemented and verified locally; not yet pushed
- **Next action:** push, open PR against feat/compose-edition, retarget main after #28
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
