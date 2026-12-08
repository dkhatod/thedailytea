---
id: TASK-DK0368
title: "Step 3a: a private corpus of real days, poured through flow.js"
owner: "Dhruv Khatod"
branch: ""
base: "6f9ff91c8be1fa90f170816bc84d1e30bb3f044e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

A new dev account with real sources has ingested real items; four or more real days are captured to private JSON under harness-local/; each day is converted to the flow.js material format and poured through flow.js; a report lists every fact the pour needed and the facts contract lacks, and what each source cannot state.

## Non-goals

No production code change except turning on the YouTube keyless length pass in the new account's source config. Nothing committed that holds real content.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner said: create a new dev account and set it up; the dev DB is not real. 'A day' is the items a paper would see for one compose, cut by date window from the fresh pool.
- **Questions asked:** Owner: real data yes, pour real days through flow.js before the facts contract is frozen; YouTube without a key (verified: `duration_limit` pass exists, off by default).
- **Beyond the ask:** The pour is the outside judge of the facts contract: real material decides its fields, not the fixture.
- **Raw material:** Real items from YouTube, Substack, AniList and RSS fetched now; `flow.js`, `material.js`; the corpus scout report.
- **Method and tools:** One warm DeepSeek delegate: dev account via the API, sources, the worker's ingest, a psycopg capture script, a converter, a private pour page.
- **Independent proof:** The pour's own pages (screenshots kept private) and the checker's result on them; counts per fact per source.
- **Rewritten ask:** Capture real days and pour them through flow.js, and report what the facts contract must hold.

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
### 2026-11-15T16:35:45+00:00 composition: RULE-006, INBOX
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
