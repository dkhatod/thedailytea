---
id: TASK-DK0436
title: "Review responsive reader implementation"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal
Review the responsive reader against the approved behavior and report reproducible defects.

## Non-goals
Do not change implementation, commit, run the full gate, or delegate.

## Definition
- **Assumptions and readings:** The approved policy in the review request governs the uncommitted reader; concurrent edits may change the snapshot.
- **Questions asked:** None needed; the review request specifies the policy and permissions.
- **Beyond the ask:** Protect reader continuity and make failures actionable.
- **Raw material:** Current source, actual callers, contracts and tests.
- **Method and tools:** Trace input and state ownership; probe adversarial transitions and accessibility.
- **Independent proof:** Targeted tests or reproducible source-level counterexamples at the consuming boundary.
- **Rewritten ask:** Review the actual reader against approved behavior, falsify continuity and recovery, and report precise evidence and limits.

## Budget
- Focused read-only checks only; no full gate.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** A reader receives the correct frame, position and A4 print.
- **Plausible failure:** Stale state, silent omissions, broken associations and order can defeat superficially valid plans.
- **Falsifier:** Exercise failures, empty results, retries, races, ambiguous identity and print; compare valid cases.

## Plan
1. Trace changed components, consumers and tests.
2. Probe risky transitions and document concrete defects.
3. Report evidence, limits and concurrent edits.

## Progress
- Review started.

## Recall
### 2026-11-19T22:52:05+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-19T22:52:05+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Review findings reported to requester; no implementation edits.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Existing focused reader tests pass. | `cd frontend && npx vitest run src/lib/reader/state.test.ts src/lib/reader/frameContinuity.test.ts src/lib/reader/PrintEdition.render.test.ts` | 3 files, 18 tests passed. | Browser rendering, accessibility, and the untested failure scenarios. |
| The reviewer examined Svelte diagnostics. | `cd frontend && npx --no-install @sveltejs/mcp svelte-autofixer ./src/lib/reader/Reader.svelte --svelte-version 5` | No issues; effect suggestions returned. | Behavioral correctness. |

## Blockers
- Full verification and product edits are explicitly out of scope. The working tree has concurrent uncommitted changes.

## Terminal Status
- **Current state:** Review completed with source-level counterexamples and focused test results.
- **Next action:** Owner triages findings and verifies fixes against the browser consumer.
- **PR:** none.
- **Merge commit:** none.

## Verification
- Focused tests only; no full gate, as requested.
