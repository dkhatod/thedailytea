---
id: TASK-DK0546
title: "Choose onboarding sources"
owner: "Dhruv Khatod"
branch: ""
base: "710ebc68680996a450ce4ba4e2459019c23af96e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal

Let a reader select the sources for their first paper in a bounded scrolling list.

## Non-goals

Do not change sources on another paper or start a server.

## Definition

- **Assumptions and readings:** The owner chose checked defaults and a bounded scrolling list; apply the selection when creating the paper.
- **Questions asked:** The owner selected choose what to follow and scrolling inside a bounded list.
- **Beyond the ask:** Preserve no-JavaScript use, user scoping, transactional creation, and other papers.
- **Raw material:** Onboarding API and source repository contracts, source manager, and first-paper tests.
- **Method and tools:** Test the source-selection consumer before implementation; use focused checks.
- **Independent proof:** Tests exercise scoped selection, empty and unknown selection, and existing requests without selection.
- **Rewritten ask:** Let a first-time reader safely choose a varied starter paper, with an accessible scrolling list.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The first-paper request applies checked sources to that paper.
- **Plausible failure:** A stale form removes unseen sources or affects another paper.
- **Falsifier:** Unit and disposable-Postgres consumer tests cover foreign IDs, unseen sources, retries and other papers.

## Plan
1. Test and implement transactional paper-scoped source selection.
2. Add the accessible source picker and move unrelated component copy to pluginCopy.ts.
3. Extract onboarding API shapes and preparation into focused modules to respect existing size budgets; verify focused consumers.

## Progress
- 2026-12-04: Added a keyboard-scrollable checkbox picker and transactional paper-scoped selection. The owner requested focused checks and no server startup. An existing starter paper initially retained only Substacks; setup now reconciles missing defaults without reviving removed sources or resetting existing state.

## Recall
### 2026-12-04T03:35:26+00:00 onboarding: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/onboarding/SourcePicker.svelte`
- `backend/app/services/onboarding_setup.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Selection unlinks only unchecked sources from the current paper and retries preserve the result. | `uv run pytest backend/tests/test_onboarding_db.py backend/tests/test_onboarding_first_db.py -q` on a newly created disposable local database | 13 passed; database removed. | Visual appearance in the user browser. |
| The checkbox form and source actions work without client-side interaction. | Isolated-cache `npx vitest run` for onboarding action, render, load, source actions, source utility and source render tests | 117 passed. | Browser rendering and real network. |
| The application type-checks. | `cd frontend && npm run check` | 0 errors; 3 pre-existing curated warnings. | Full suite. |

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
- The owner saw only Substacks before the legacy-paper reconciliation fix; a fresh visual check is needed. Full verification was not run at the owner's request.

## Terminal Status
- **Current state:** Implementation and focused checks pass; real-reader visual review remains.
- **Next action:** Ask the owner to refresh onboarding and inspect the new selector.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
