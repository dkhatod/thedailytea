---
id: TASK-DK0594
title: "Audit product documentation against reader decisions"
owner: "Dhruv Khatod"
branch: "docs/product-architecture"
base: "45b6dccd8c5e4a5b8cd72f89ec0f48e4000c4566"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-12"
updated: "2026-12-12"
---

## Goal

Identify which current documents developers can trust and where guidance conflicts with product direction.

## Non-goals

Do not rewrite public docs, change code, approve ADRs or review old mockups.

## Definition
- **Assumptions and readings:** Audit current working files, including uncommitted direction. History is evidence, not policy.
- **Questions asked:** Owner chose Muse Ember for scouting and implementation. Archive is a library with occasional contextual reuse.
- **Beyond the ask:** Test guidance against a new developer's real path to a consumer.
- **Raw material:** Owner decisions, docs index, ADR statuses, source and tests at the working revision.
- **Method and tools:** Six read-only reviews, then manager checks competing claims with line references.
- **Independent proof:** Trace recommendations to a governing document and verify technical assertions against consumers.
- **Rewritten ask:** Map the smallest safe docs changes without treating proposed behavior as shipped.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A developer can distinguish direction from implementation.
- **Plausible failure:** A proposed rule replaces a working contract.
- **Falsifier:** Compare proposed ADR-0149 with the actual subscription path; keep accurate historical records.

## Plan
1. Establish status and scope.
2. Collect six separate reports.
3. Reconcile evidence before proposing edits.

## Progress
- 2026-12-12: Read pioneer standard and routine. Manager owns verification and synthesis, scouts report only.

- 2026-12-12: First pass surfaced leads, not sign-off. Confirmed source pool limit and recorded exclusions, source vs link distinction, and different version rules for marks and sources. No runtime claims. Six deeper Muse briefs now combine investigation, counterexamples and proposed corrections. Detailed evidence stays local; short receipts only.

- 2026-12-12: Verified 303 distinct inventory paths against docs/**/*.md with none missing. Checked ADR-0088 amendment 10 accepted despite stale proposed label; amendment 12 supersedes a narrower sentence, not the whole amendment. Second-paper status mismatch is a code-path inference, not DB proof. Keep it separate from product direction.

- 2026-12-12: Reconciled all six static reports in `harness-local/agent-workflow/evidence/DK0594/synthesis.md`. Recording exclusions and explaining them to a reader are distinct. Keep research separate from public docs edits.

## Recall
### 2026-12-12T17:29:51+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Local briefs: `harness-local/agent-workflow/briefs/audit-*-depth-2026-12-12.md`. Evidence destination: `harness-local/agent-workflow/evidence/DK0594/`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Current curated intake has a per-source limit. | `grep -n SOURCE_POOL_CAP backend/app/services/curated_compose.py` | 40, applied before selection | No runtime or reader-visible explanation proved. |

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
- None in the isolated checkout. The shared portability fix removes the scrub finding.

## Terminal Status
- **Current state:** Reviewed six static reports. No runtime proof.
- **Next action:** Owner review of local branch. Focused checks only; no gate or full suite by request.
- **PR:**
- **Merge commit:**

## Verification

``` bash
git diff --check dc15f646 HEAD
```
