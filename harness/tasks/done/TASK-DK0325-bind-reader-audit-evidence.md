---
id: TASK-DK0325
title: "Bind reader audit evidence to a private run"
owner: "Dhruv Khatod"
branch: ""
base: "986618cc86bc59ee36d5cb5a2ce3e1b77ec3355f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Bind a reader gap audit to a private renderer snapshot and an exact supplied plan. Report the evidence and its limits without calling an unverified plan current.

## Non-goals

Do not change the composer, reader layout, or another agent's work. Do not claim all seven DK0322 invariants or editorial quality are complete.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asks us to continue DK0322 and commit our changes. A private snapshot is safer than an arbitrary existing server.
- **Questions asked:** The owner chose to continue building rather than wait for DK0321, and asked for a commit.
- **Beyond the ask:** Prevent stale evidence from looking like a current quality verdict.
- **Raw material:** DK0322, the real reader route, the different long-read plan digests, and browser-drawn pages.
- **Method and tools:** Freeze a private frontend copy, run its development reader, and measure the pinned plan with Playwright.
- **Independent proof:** Fail tests on a stale plan and changing renderer; run the browser twice on frozen input and inspect the evidence.
- **Rewritten ask:** Give agents reproducible reader-side gap evidence without mixing inputs or another agent's renderer, and state what the checks cannot prove.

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

- **Consumer and outcome:** An agent needs a page-level report tied to the exact reader and plan it examined.
- **Plausible failure:** A matching material hash or Git HEAD hides a changed plan, renderer, or dependency.
- **Falsifier:** Change each binding and require a stale or incomplete result. A stable private reader and identical inputs must produce matching evidence.

## Plan
1. Inspect existing reader and provenance infrastructure.
2. Add a private snapshot and binding, with red and green tests.
3. Verify the real browser and commit only the owned changes.

## Progress
- 2026-11-11: Added exact-plan freshness checks and a private reader snapshot. Two browser runs with the same plan and snapshot hash gave the same page findings, while HEAD changed between runs.

## Recall
### 2026-11-11T17:11:22+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-11T17:11:22+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/scripts/README-reader-gap.md` documents the command and its limits.
- `/tmp/tea-snapshot-7.json` and `/tmp/tea-snapshot-8.json` hold the local browser observations.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Different plan bytes do not produce a current defect list. | `npm run test:unit -- --run src/lib/layout/readerGapAudit.test.ts` in frontend | Pass. | The caller-selected reference is not independently current. |
| Private source and dependency changes change the renderer fingerprint. | `npm run test:unit -- --run src/lib/layout/readerSnapshot.test.ts` in frontend | Pass. | Browser executable, system fonts, remote resources, and generated assets are not bound. |
| The copied reader can produce repeatable page observations. | `/tmp/tea-snapshot-7.json` and `/tmp/tea-snapshot-8.json` | Same snapshot digest and page observations. | Git HEAD differed, one page was unmeasured, and this is not a current-build claim. |
| The complete frontend unit suite passes. | `cd frontend && npm run test:unit -- --run` | 1362 tests passed. | The full project gate. |
| Full verification is blocked. | `make verify-full` | Ruff E501 in other agents' backend tests. | Later full-gate stages did not run. |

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
- `make verify-full` stops on Ruff E501 in `backend/tests/test_composition_overfull.py:66` and `backend/tests/test_composition_turn.py:57`. Other agents own these files.

## Terminal Status
- **Current state:** Implementation and focused verification are complete; the full gate is blocked by concurrent backend lint errors.
- **Next action:** Re-run `make verify-full` after the other agents fix the two Ruff errors. Then gate this task for review.
- **PR:** Not requested.
- **Merge commit:** Not merged.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
