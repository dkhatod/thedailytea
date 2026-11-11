---
id: TASK-DK0303
title: "One media payload, so a page can read any medium"
owner: "Dhruv Khatod"
branch: ""
base: "e2499432f0a24157feea4ce78c5ae6a66a807249"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every media item — a video, an episode, a podcast, an event — carries **one documented payload shape**, so a page reads a
medium without knowing which plugin produced it, and a new media plugin costs a mapping rather than a page change.

## Non-goals

- Any layout, block kind or reader change. The contract comes first; `TASK-DK0302` brings the first real sample.
- A new item type per medium. The envelope already carries `type`; this is about the `payload` inside it.
- Deciding what a media entry *looks* like (two shapes, art or text row: the owner's rulings, `TASK-DK0252`).

## Definition

**Reading.** Two media plugins exist and each invents its own payload:

| plugin | emits | fields it carries |
|---|---|---|
| `plugins/youtube/` | `type="video"` | `duration_s`, `thumbnails{}`, `channel`, `live`, `stats{}` |
| `plugins/anilist/` | its own type | `airingAt`, `episodes`, `siteUrl`, `status`, `format`, `coverImage`, `title` |
| `event` (first-party) | `type="event"` | `starts_at`, `location`, `date_text`, `timezone` |

And the SDK's envelope is explicit that this is deliberate — *"The envelope is closed; `payload` is free-form JSON owned by the
type"* (`plugins/sdk.py`, `Item`) — which is right for a plugin and wrong for a **page**: a page that can print a video cannot
print an episode without a second rule.

**Assumptions.** (1) One shape must cover a *medium* — art, creator, length, when it is available, where to open it — without
becoming a union of every API. (2) The owner's rulings constrain it: *two shapes* (with art, without art), *"out today", never a
countdown*, a future date printed as a date, the description **never printed**, and an entry never skipped for lacking art.
(3) A live music/airing schedule is the evidence for the forward look (`TASK-DK0276`), so "when" must be two facts: `available_at`
and `upcoming` — not one timestamp.

**Ambition.** Goal beyond the goal: the paper can answer *"what is on today, and what is coming"* for any medium, from any
source, because the shape speaks about the medium rather than about the API.

**Rewritten ask.** Propose the contract: the fields, which are required, which a page may print, and the mapping table from each
of the three payloads above. State what the contract **refuses to carry** and why (a description, a countdown, a score), and what
an existing consumer (`plugins/sdk.Item`, `intent.contract`, the reader) needs to change — or why nothing does.

**Falsifiers.**

1. Each of the three payloads maps onto the contract with no field invented and none dropped silently — a table, every field,
   `mapped as` or `not carried, because`.
2. Every required field is obtainable by at least two of the three (a contract satisfied by one source is that source's shape).
3. The owner's four rulings appear as constraints on the contract, not as polish: two shapes, "out today" vs a date, description
   never printed, never skipped for lacking art.
4. It says what breaks if a plugin emits the old shape — the fallback, named.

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

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read the three payloads and the SDK envelope; list every field.
2. Write the contract with required/optional and the per-source mapping table.
3. Reconcile with `TASK-DK0302`'s real sample when it lands; state the consumer changes (or that there are none).

## Progress
- <date>: <what happened, what was decided>

## Recall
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
