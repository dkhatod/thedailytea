---
id: TASK-DK0551
title: "Investigate half-empty article continuation"
owner: "Dhruv Khatod"
branch: ""
base: "625561846a739c5816e041492ef7ecb879eb1f27"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal
Explain the pictured continuation and trace why YouTube appeared in More rather than the composed edition.

## Non-goals
Do not change the composition engine or the reader during this investigation.

## Definition
- **Assumptions and readings:** The screenshot and linked edition are the same paper; verify rather than assume cached corpus matches it.
- **Questions asked:** None needed for a read-only investigation; distinguish observed facts from hypotheses.
- **Beyond the ask:** Identify the structural failure and the decision evidence needed for a general remedy.
- **Raw material:** The live reader, edition data, composition plan, source material, and selection code.
- **Method and tools:** Inspect the authenticated reader and trace decisions through code and recorded data.
- **Independent proof:** Match the live article and video to their edition records and relevant code; report missing evidence.
- **Rewritten ask:** Explain why this paper left half a page empty and why a YouTube item stayed in More, and identify evidence-backed remedies.

## Budget
- Read-only investigation; preserve unrelated work in the shared checkout.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The reader needs a truthful explanation of this edition.
- **Plausible failure:** A similar cached plan or a generic code path could be mistaken for the live decision.
- **Falsifier:** Compare IDs and layout with the live edition and inspect actual selection records.

## Plan
1. Inspect the live edition and source data.
2. Trace layout and selection mechanisms.
3. Report observed causes, uncertainties, and next steps.

## Progress
- 2026-12-04: Started a read-only investigation; the checkout contains unrelated changes.

## Recall
### 2026-12-04T23:18:55+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
