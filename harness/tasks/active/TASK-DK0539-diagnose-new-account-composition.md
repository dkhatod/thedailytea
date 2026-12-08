---
id: TASK-DK0539
title: "Diagnose new account composition failure"
owner: "Dhruv Khatod"
branch: ""
base: "fc797cc58a77c8cb200ace0a10f50d472166ac9f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-03"
updated: "2026-12-03"
---

## Goal

Find why the new demo account cannot compose its paper, fix the cause, and prove a fresh edition reaches the reader.

## Non-goals

Do not change account data or remove sources as a substitute for a fix.

## Definition
- **Assumptions and readings:** The supplied account belongs to the local demo application; the YouTube source may be relevant but is not presumed causal.
- **Questions asked:** None yet: the owner supplied the account, symptom, and source and authorized demo-data work.
- **Beyond the ask:** Preserve diagnostics and verify the actual signed-in reader, not only a unit helper.
- **Raw material:** Failed job records and backend error, the account's real source facts, composition code, and reader output.
- **Method and tools:** Trace the stored job and reproduce at the narrowest real seam; add a failing regression before the smallest fix.
- **Independent proof:** The original account produces a new readable edition and the regression plus appropriate verification pass.
- **Rewritten ask:** Diagnose the new-account composition failure from its actual inputs and fix the general cause without removing the source.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1. Trace the failed jobs and reproduce the cause.
2. Prove the defect with a regression, then implement the smallest safe fix.
3. Compose and inspect a fresh edition through the real reader; run proportionate verification.

## Progress
- 2026-12-03: Both failed jobs stored curated-failed. A read-only replay found TextLine validation rejecting a negative timecode width: the phone wall tried to draw eleven items in a five-pixel strip.
- 2026-12-03: The typed band regression failed first. The wall now refuses a strip too small for its timecode and reports overflow. Two different wall consumers are covered; all 15 videos remained represented in both frames in the original-input replay.
- 2026-12-03: Restarted the local worker and composed edition 1 through the signed-in reader. Job 138 succeeded; A4 and phone plan endpoints returned 200 and each included 16 YouTube pictures.
- 2026-12-03: The screen, desk-form and proof-sheet test modules passed 43 tests. Fixed two stale duplicate test desk rows by using the shared fixture. The owner deferred the full gate.

## Recall
### 2026-12-03T15:52:34+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
- The owner deferred the full verification gate.

## Terminal Status
- **Current state:** Reader-level composition verified; full gate deferred.
- **Next action:** Run final verification when the owner requests it.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
