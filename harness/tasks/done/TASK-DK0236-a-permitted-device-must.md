---
id: TASK-DK0236
title: "A permitted device must say whether anything draws it"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`stances.py` says a stance *may* permit a device that no renderer draws yet, and nothing records that gap: the
plan says the device is permitted, the page prints nothing, and no reader or report can tell "the voice chose restraint"
from "the renderer cannot do it". Done means every permitted-but-undrawn device is named in the plan's record with that
reason, and a composition that depends on one is flagged rather than silently thinner.

## Non-goals

No renderer work: this task does not draw the missing devices. No stance change, no new device. It does not
fail a build for a permitted device (a stance may be ahead of the renderer) — it makes the gap visible.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Two readings: (a) a permitted device that nothing draws is a bug to refuse, (b)
  it is a deliberate roadmap gap that must be *stated*. `stances.py`'s own docstring argues (b): refusing it would mean
  editing every stance file when a renderer lands. I chose (b), and the task is to make the gap machine-readable.
- **Questions asked:** none needed; the sweep found it and the owner asked for guardrails that prevent odd generation.
  A silently absent device is exactly that: a page that is thinner than its voice promised, with nothing saying why.
- **Beyond the ask:** a professional would keep a **capability list with an owner** — device name, verifier (a renderer
  test or a capture), and the version it landed — so "permitted" and "drawable" converge by evidence and the list cannot
  rot. That is the same shape as the vocabulary register, one layer out.
- **Raw material:** `stance/stances.py` (the device registry and its docstring), `intent/devices.py` (what the composer
  chooses), the reader's components (what draws a pull quote, a figure, a band, a placard), the plan's device record, and
  the register's class model (`vocabulary.py`) as the pattern to copy.
- **Method and tools:** enumerate the device names a stance may permit; for each, find the smallest evidence that
  something draws it (a renderer test, a captured page, a component that consumes it); record the table; make the plan
  state `permitted-not-drawn` per device with the reason.
- **Independent proof:** three checks: (1) a stance permitting an undrawn device composes, and the plan records
  `permitted-not-drawn` naming it; (2) a stance permitting only drawn devices records none, so the field is not noise;
  (3) a test that every device in the table is either drawn-by-evidence or listed as a gap — the table cannot rot
  silently.
- **Rewritten ask:** "Say which permitted devices nothing draws: keep one table of device → evidence, record
  `permitted-not-drawn` in the plan, and let a report tell restraint from a renderer gap."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. List the device names a stance may permit, and for each record the smallest evidence that a renderer draws it.
2. Decide where the table lives: beside the stance registry (one author) or as data with a test (like the register).
3. Emit `permitted-not-drawn` in the plan's device record, naming the device and the reason.
4. Three checks as above, and one that fails when a drawn device is missing from the table.
5. Composition suite; no renderer change.


## Progress
- 2026-11-11: opened from the guardrail sweep. A stance may permit a device no renderer draws,
  and the plan cannot currently tell restraint from a gap.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
