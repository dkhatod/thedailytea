---
id: TASK-DK0277
title: "Review closing furniture and rendered slice"
owner: "Dhruv Khatod"
branch: ""
base: "7ff1ff5039bcfe43eff9b3798c6e34c0139727e9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

<!-- Adopted by the manager from a delegate's report: a delegate names a second defect, it does not open a task. The
     content was worth keeping, so it is kept here, with the manager as owner. -->

## Goal

Review commits 0ada00b and 3f9c5b0 against actual block dispositions and the rendered slice. Report actionable defects and the limits of the evidence.

## Non-goals

Do not change composition code, other contributors' work, or the owner's editorial policy.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Review the named commits, not concurrent edits. Treat the surface as an intermediate witness, not the reader.
- **Questions asked:** None needed — the review target and surface are explicit.
- **Beyond the ask:** Probe neighboring cases and the classifier-to-renderer handoff, not just the reported example.
- **Raw material:** The commit diffs, source blocks, tests, plan outputs, ADR 0079, and rendered slice.
- **Method and tools:** Inspect the parent and commits, run focused reproducible probes, and inspect the surface in isolated Chrome.
- **Independent proof:** A concrete input, execution result, and code path must support each defect; a browser must support each visual claim.
- **Rewritten ask:** Independently review the trailer change and page surface, identify actionable regressions and evidence gaps, and distinguish editorial judgment from implementation proof.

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

- **Consumer and outcome:** A reader should receive story text and pictures without platform furniture or silent loss.
- **Plausible failure:** A per-block classifier can still delete content, or a plan can disagree with the rendered page.
- **Falsifier:** Probe real and adjacent blocks against the named commit and compare plan dispositions with the browser surface.

## Plan
1. Inspect named commits and policy.
2. Probe actual and neighboring inputs.
3. Inspect the browser surface and report evidence.

## Progress
- 2026-11-11: Started an independent review of the named commits.

## Recall
### 2026-11-11T13:14:54+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
