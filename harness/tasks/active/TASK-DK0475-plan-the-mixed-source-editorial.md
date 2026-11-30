---
id: TASK-DK0475
title: "Plan the mixed-source editorial build"
owner: "Dhruv Khatod"
branch: ""
base: "66ae8886adb58db88af3184a33ea7e1cb3f037d6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-25"
updated: "2026-11-25"
---

## Goal
Plan and staff a staged build for prose-first News and supported mixed-source turns.

## Non-goals
Do not change product code, cross a reserved seam, or change the existing integration order during this task.

## Definition
- **Assumptions and readings:** Staff five implementation roles and one Hy4 monitor. Use waves on the laptop. Keep existing queue ownership intact.
- **Questions asked:** No input blocks the boards. Ask before changing desk order or requiring cross-desk adjacency.
- **Beyond the ask:** Require a held-out no-pair case and an exact continuation acceptance check before scaling forms.
- **Raw material:** Reader1, mixed.html, Decision 115, ADR-0097, Craft8, and the existing merge queue.
- **Method and tools:** Give each lane one owner and a falsifier. Use curated swarm messages and a written dependency map.
- **Independent proof:** Review coherent sequences at reading size and use deterministic source/plan checks in later implementation waves.
- **Rewritten ask:** Build News as reading, prove one valuable mixed-media turn, and keep both truthful and reversible.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Five implementers receive actionable briefs and an escalation route.
- **Plausible failure:** A good render can hide a wrong article or a disruption to configured desk order.
- **Falsifier:** Use matching plans, held-out editions and a continuation trace after approval.

## Plan
1. Check the live queue and answer active questions.
2. Write the lane plan and integration criteria.
3. Staff the monitor and safe preparation; stage gated work.

## Progress
- 2026-11-25: Rejoined curated as OakNova and sent answers to the Craft8 kickoff.

## Recall
### 2026-11-25T15:23:20+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/r11-mixed-source-build-plan.md`
- `harness-local/agent-workflow/handoffs/2026-11-24-r11-manager-resume-6.md`

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| The build has five bounded delivery roles and one supervisor. | Local build plan and agent dispatch receipts | Craft8 was already commissioned; monitor and cover preflight dispatched; remaining roles staged by dependency. | No production implementation, render quality or sustained monitor operation is proved. |
| Craft8 received manager rulings. | `pi-messenger-swarm send` in curated as OakNova | Three questions answered in channel with scope guard. | Does not establish that the board exists or passes. |

## Blockers
- Production edits await Craft8 proof and review, current queue gates, and seam checks.

## Terminal Status
- **Current state:** Plan recorded and safe starter roles dispatched.
- **Next action:** Read swarm replies, record concrete rulings and judge the board before authorizing edits.
- **PR:** None.
- **Merge commit:** None.

## Verification
- `uv run harness/bin/harness.py task update TASK-DK0475 --status READY_FOR_REVIEW --docs-only` runs `make verify-docs`.
