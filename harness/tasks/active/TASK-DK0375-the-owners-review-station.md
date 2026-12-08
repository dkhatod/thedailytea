---
id: TASK-DK0375
title: "The owner's review station for composed editions"
owner: "Dhruv Khatod"
branch: ""
base: "ade9df5073e0f3505602e6c92d085900a118d9b6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

A dev-only route `/dev/curated/review` where the owner reads every composed edition (the seven fixture editions, and the private real days when present) page by page, at A4 and phone frames, beside the reference `edition.html` pages, with the critic's findings and badness, a fit overlay, 'why is this here' reasons on click, and the answer key's picks marked; plus a one-command refresh.

## Non-goals

Not the product reader (step 5). No product route, no API change. No content committed from the private corpus.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asked when he gets a visual to review. Contact sheets are static; the plan's judge (§6 item 4) needs a surface where every page, its findings and its reasons are one click away. Built now against the stub compose so it is ready when the real pour lands.
- **Questions asked:** Owner: 'when will I get a visual I should be able to review'; contact sheets must show every page, the checker's result and the unviewed pages.
- **Beyond the ask:** The review surface doubles as the regression tool: every composer change can be read edition by edition against the reference and the last accepted run.
- **Raw material:** The step-1 renderer (`frontend/src/lib/curated/`), the dev route, `flow.book.compose`, the critic as it lands, the answer key, `edition.html`.
- **Method and tools:** One DeepSeek delegate (frontend + a small backend dev command), Svelte skills, Playwright proof; swarm with lanes A and C.
- **Independent proof:** A Playwright test that opens every edition and page; the owner's use of it.
- **Rewritten ask:** Give the owner one place to judge the engine's pages fast and truthfully.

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
### 2026-11-15T21:37:01+00:00 layout: INBOX, INBOX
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
