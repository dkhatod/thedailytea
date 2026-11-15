---
id: TASK-DK0377
title: "Step 5a: migration, the curated compose service and storage"
owner: "Dhruv Khatod"
branch: ""
base: "73af5450b936db6e560071fd23eb9f43cc94adb9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

Plan step 5 tasks 2-4 (ADR-0089): a migration (`profiles.composer` accepts `curated`; table `edition_page_plans`, append-only, user-scoped); a curated compose service (pool -> facts -> editor -> flow per frame -> critic); dispatch on `profiles.composer`, the binding rule per engine, and the write (composer_plan, page-plan rows, placement-less edition_items); a curated failure fails the job with a structured reason.

## Non-goals

No API route, no reader change (tasks 5-6). No change to the legacy engine's output.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** ADR-0089 accepted. The scout's step-5 plan names the seams by path:line; re-verify before relying.
- **Questions asked:** Owner: page-plans table; default flips at step 9; failure fails the job, no fallback.
- **Beyond the ask:** Prove determinism (two composes, identical bytes) and scoping (another user's rows invisible) at the service and repository, not only in helpers.
- **Raw material:** ADR-0089; plan step 5; `harness-local/agent-workflow/evidence/dk0376/step5-plan.md`; services/compose.py, composer_record.py, edition_writer.py, repositories/editions.py; migrations.
- **Method and tools:** One fresh DeepSeek delegate, TDD against real Postgres, memguard.
- **Independent proof:** Repository and service tests against Postgres; a legacy paper composes byte-identical; the seven fixture editions compose twice to identical bytes.
- **Rewritten ask:** Make a curated paper's edition compose, store and refuse honestly in the worker, without touching the legacy path's output.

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
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-15T23:39:30+00:00 schema: INBOX, INBOX
### 2026-11-15T23:39:30+00:00 composition: RULE-006, INBOX
### 2026-11-15T23:39:30+00:00 api: INBOX, INBOX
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
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
