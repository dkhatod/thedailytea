---
id: TASK-DK0373
title: "Step 2: the magazine style composed on the server"
owner: "Dhruv Khatod"
branch: ""
base: "05df607a89f2d85bff34eb199f19ed8ea7637c39"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

From the seven fixture editions' editorial plans the engine produces the same page count and the same items on each page as `baseline-static.json`, differences listed and explained; the checker's rules run on the page plan in the test suite; page kit §11 defects closed one by one with a check each; a one-column phone proof composes; the owner accepts the pages as equal to or better than `edition.html`.

## Non-goals

No editor (step 4 supplies plans later; fixtures supply them now), no product reader path (step 5), no new style.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Step 1 proved the lines. Step 2 ports the rest of `flow.js` and the checker. The flow's parts depend on each other, so the warm step-1b agent proposes the split before lanes start.
- **Questions asked:** Owner: phone one-column proof at step 2; contact sheets show every page of the seven editions and the real days with the checker's result and the unviewed pages named.
- **Beyond the ask:** Badness tracked per edition from the first run, so later steps see regressions as numbers, not impressions; the checker as a library on the page plan, not a browser-only script.
- **Raw material:** `flow.js`, `check.mjs`, page kit §5, §7, §9, §11, `baseline-static.json`, the contracts, the step-1 code.
- **Method and tools:** A split proposal from the warm agent, then up to three DeepSeek lanes on the swarm; manager review of contact sheets.
- **Independent proof:** Membership parity with the baseline; the checker in the test suite with negative controls; the owner's eye on the contact sheet.
- **Rewritten ask:** Compose the whole magazine on the server as well as the reference does, measured, and better where page kit §11 says it is wrong.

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
### 2026-11-15T21:07:08+00:00 composition: RULE-006, INBOX
### 2026-11-15T21:07:08+00:00 layout: INBOX, INBOX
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
