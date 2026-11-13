---
id: TASK-DK0362
title: "Trace intent curation to reader"
owner: "Dhruv Khatod"
branch: ""
base: "b9868883d88f80470c7d726f885ebb8950db98c1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-13"
updated: "2026-11-13"
---

## Goal

Trace a reproducible mixed-day intent sequence through pagination and the reader's reported figure overflow. Identify the smallest evidence-backed next implementation slice and its acceptance checks.

## Non-goals

Do not change ranking policy, production behavior, archive contracts, settings, or the reader design during investigation. Do not replace the intent or legacy engine.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Build on intent, with legacy as a comparison and fallback. Investigate both composer and real-reader boundaries before proposing changes.
- **Questions asked:** The owner approved the proposed mixed-day milestone and two parallel lanes. Stop and ask before a consequential contract or reader-visible change.
- **Beyond the ask:** Connect curated editorial decisions to complete, correctly rendered content and a reviewable edition.
- **Raw material:** Intent source and mixed-day inputs, stored and fresh plan hashes, actual reader geometry, north star, and applicable ADRs.
- **Method and tools:** Use two bounded independent scouts, isolated artifacts and browser ports, explicit controls, and manager review.
- **Independent proof:** Reproduce plan-to-page membership and reader box geometry from named inputs; use controls and record what each probe cannot establish.
- **Rewritten ask:** Trace the smallest credible path from intent curation to an honest, readable paper, and propose the next reversible implementation slice.

## Budget
- Use at most two concurrent Dirk scouts. Keep each lane read-only except for isolated private evidence. The manager reviews before implementation.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The reader receives ordered, complete material and faithful composition from the actual intent plan.
- **Plausible failure:** A planned shared page can become separate pages; a planned fit can overflow in the reader.
- **Falsifier:** Compare named input membership and placements across stages; measure the actual sheet and verify a valid non-overflow control.

## Plan
1. Recall composition and layout evidence and dispatch two read-only lanes.
2. Review findings and independently check the highest-risk claims.
3. Record the outcome and obtain alignment before any consequential implementation.

## Progress
- 2026-11-13: Owner approved intent-led mixed-day milestone and two parallel investigations.

## Recall
### 2026-11-13T16:00:24+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-13T16:00:24+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Existing reader evidence: `harness-local/agent-workflow/evidence/dk0360-reader-fit/README.md`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Investigation is in progress. | Agent reports and manager review are pending. | Not yet established. | No implementation or end-to-end proof. |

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
- **Current state:** Investigation in progress.
- **Next action:** Recall relevant evidence and dispatch two scouts.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
