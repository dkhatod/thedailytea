---
id: TASK-DK0379
title: "Pictures resized for the page"
owner: "Dhruv Khatod"
branch: ""
base: "2018ad23b5ae961ec2dfac9c25ec98aec525e654"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

The reader loads each picture resized to the size it is drawn at, from a same-origin SvelteKit route backed by a scoped, cached Pillow resize in the backend, so a real edition opens fast and no open proxy exists.

## Non-goals

No change to how the composer chooses or places pictures. No CDN. No video.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Owner, 16 Nov: resize now, Pillow in the backend, only the reader's own items' pictures.
- **Questions asked:** Library (Pillow, owner) and timing (now, owner); route, widths and cache shape go in the ADR for the owner.
- **Beyond the ask:** srcset by device pixel ratio so print and phone are both sharp; SSRF limits; the proxy records measured sizes.
- **Raw material:** heavy-2026-11-14's 4.7 MB lead picture; image_size.py; the curated reader's picture primitive.
- **Method and tools:** One warm DeepSeek delegate, ADR first, TDD, an e2e through the real reader.
- **Independent proof:** Scoping 404 tests, SSRF refusals, a byte measurement before and after on the real lead picture, the e2e.
- **Rewritten ask:** Serve every picture at the size the page draws it, safely and cached.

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
### 2026-11-16T04:28:58+00:00 api: INBOX, INBOX
### 2026-11-16T15:35:43+00:00 schema: INBOX, INBOX, INBOX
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
