---
id: TASK-DK0432
title: "Propose production reader phone-frame selection"
owner: "Dhruv Khatod"
branch: "feat/composition-overhaul"
base: "e9bf68e990be6b0124e539322d0868b6530e3add"
status: IN_PROGRESS
subproject: layout
depends_on: []
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal

Propose the smallest robust production reader frame-selection design, grounded in the real consumer path and falsifiable tests.

## Non-goals

Do not implement product changes, run full suites, modify user artifacts or databases, or commit.

## Definition
- **Assumptions and readings:** The owner approved investigation, not a reader-visible policy. Read frontend and root rules, vision, requested skills, and real source paths.
- **Questions asked:** The owner requests a proposal and approval choices; present open policy questions rather than inventing approval.
- **Beyond the ask:** Preserve continuity, accessibility, immutable editions, and useful recovery across resize and navigation.
- **Raw material:** TASK-DK0430 evidence, actual reader loader, API, persisted-frame contracts, print and viewport code, tests and vision.
- **Method and tools:** Trace callers and state, inspect existing evidence and breakpoints, compare reversible designs, and document precise falsifiers.
- **Independent proof:** Proposed browser-to-API tests cover both schema versions, viewport sizes, missing frames, and request ordering.
- **Rewritten ask:** Recommend a minimal reader-visible responsive frame policy with explicit choices, evidence, risks, and tests, without implementation.

## Budget
- Focused source inspection and targeted non-mutating probes only; no full suites.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** Production readers receive a suitable readable edition frame.
- **Plausible failure:** A phone request can pass isolated tests while navigation, historical editions, print, or stale responses break reading.
- **Falsifier:** Exercise the production browser route and API for both versions and viewport transitions, including missing frames and delayed responses.

## Plan
1. Trace production API, state, navigation, historical data, existing policies, and vision.
2. Compare minimal policies and propose explicit approval choices and failure handling.
3. Record evidence and open limits without running full suites.

## Progress
- 2026-11-19: Traced the reader, scoped frame proxy and repository, current screen/print source, vision and TASK-DK0430 evidence. Policy approval remains with the owner.
- Recommend phone below 700 CSS px of reader host, A4 otherwise; preserve an equivalent story anchor or retain the old frame until a safe transition. Print must independently receive A4.
- A missing phone frame needs an A4 request. Curated detail omits article text, so legacy fallback alone is not sufficient. Missing frame and unauthorized edition both return 404.
- Svelte MCP CLI is not installed locally; no network installation was attempted.

## Recall
### 2026-11-19T22:28:49+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX

## Artifacts
- Proposal in task evidence and agent response.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Production currently selects A4 at 390px. | `harness/tasks/active/TASK-DK0430-prove-persisted-edition-frames.md` | Earlier isolated browser probe requested /plan/a4. | Phone rendering and composed v2 provenance. |
| Screen and print share the loaded plan. | `frontend/src/lib/reader/PrintEdition.svelte` and `frontend/src/lib/reader/state.svelte.ts` | Both consume edition.pagePlan. | Actual print output for a phone plan. |
| A missing frame and another reader's edition both yield 404. | `backend/app/services/edition_plans.py` and `backend/app/api/v1/editions.py` | Scoped lookup returns none for either. | Network failures or actual historical data prevalence. |

## Blockers
- Owner approval needed for responsive threshold, transition continuity, fallback disclosure and printing policy.
- Full gate and READY_FOR_REVIEW are not run: the owner prohibited full suites and this is a proposal, not a product change.

## Terminal Status
- **Current state:** Investigation complete; proposal awaits owner decision.
- **Next action:** Owner reviews policy and implementation evidence plan.
- **PR:** none
- **Merge commit:** none

## Verification
- No full test suite; inspect sources and prior evidence.
