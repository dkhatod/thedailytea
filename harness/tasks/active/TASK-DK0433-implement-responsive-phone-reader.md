---
id: TASK-DK0433
title: "Implement responsive phone reader frame"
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
Implement the approved responsive reader frame policy without losing reading position or v1 compatibility.

## Non-goals
Do not remove v1 support, change composition, touch existing databases or browser artifacts, or commit.

## Definition
- **Assumptions and readings:** TASK-DK0432 and the owner define the frame policy; current docs and actual consumers define the implementation.
- **Questions asked:** The owner approved the breakpoint, continuity, missing-frame, printing and ordering policy; stop if another visible choice or API is needed.
- **Beyond the ask:** Protect reading continuity and accessible recovery on resize and failed requests.
- **Raw material:** Reader state and components, persisted plan contracts, API and current design documents.
- **Method and tools:** Trace callers and seam triggers, write failing targeted tests first, then implement the smallest solution.
- **Independent proof:** Targeted tests and an isolated browser exercise the actual reader; report gaps honestly.
- **Rewritten ask:** Deliver safe responsive frame selection with trusted story mapping, explicit recovery, A4 print, fallback and race protection.

## Budget
- Focused checks and isolated browser evidence; do not overwrite artifacts or use an existing database.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** A reader keeps their place when their viewport changes.
- **Plausible failure:** Stale network responses, ambiguous identity or print can silently show the wrong frame.
- **Falsifier:** Targeted ordering and continuity tests plus isolated browser checks for real rendering and resize.

## Plan
1. Trace existing consumer, contracts, seam rules and identity; stop if required API is absent.
2. Add failing targeted tests, then implement the approved policy with narrow state ownership.
3. Verify targeted and independent browser behavior, record limitations, and run the appropriate gate.

## Progress
- Created task, recorded approved policy, and traced the reader, plan proxy, stored-plan contract, and print consumer.
- The host exists only inside the reader surface, after the initial page-source branch. The screen plan also feeds print. Responsive selection must address both before switching frames.
- The frame API already accepts `phone` and `a4`. Page primitives and block references expose `item_id`. Their presence does not guarantee an unambiguous anchor for every page.
- No production or test code was changed. The implementation and independent browser proof remain incomplete.

## Recall
### 2026-11-19T22:37:41+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-19T22:37:42+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX

## Artifacts
- Task and focused verification evidence.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| The proxy accepts frame identifiers. | `frontend/src/routes/api/editions/[id]/plan/[frame]/+server.ts` | Valid lowercase identifiers reach the scoped API. | A phone plan exists for any particular edition. |
| Print currently shares the screen plan. | `frontend/src/lib/reader/PrintEdition.svelte` | Print reads `data.edition.pagePlan`. | Any responsive print behavior. |

## Blockers
- Implementation and requested verification were not completed in this session. This is not a finding that the approved policy needs a new API or owner decision.

## Terminal Status
- **Current state:** Incomplete; no product implementation or browser proof.
- **Next action:** Implement the approved policy with targeted failing tests first, isolate A4 print and initial host measurement, and run independent browser checks.
- **PR:** none.
- **Merge commit:** none.

## Verification
- Source inspection only. No tests, browser, or gate were run.
