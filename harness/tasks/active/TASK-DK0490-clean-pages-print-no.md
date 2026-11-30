---
id: TASK-DK0490
title: "Clean pages print no source furniture (feedback forms, share bars, link lists)"
owner: "Dhruv Khatod"
branch: ""
base: "8261d4f0e0f18e814974b7972ad5d256f9605073"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-28"
updated: "2026-11-28"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** BodyCut (DK0485) prints medium articles whole, which exposes page furniture the old preview hid: the CNN 16 Nov medium prints a feedback widget, an ad-feedback form, a share bar and app/terms link lists across 4 A4 pages. The cleaner (`backend/app/curated/facts/clean.py`, phrase tables + `BodyEdit`, DK0450/DK0463) misses these shapes. Reading: widen the existing cleaner with generic structural signals, recorded as `BodyEdit`s, never CNN-only strings.
- **Questions asked:** none needed: the owner asked for magazine-grade reading, and printed furniture is plainly a defect; the fix lives in the existing cleaner (no new seam).
- **Beyond the ask:** Measure furniture on every corpus body (all hosts), not only CNN; report false positives on real prose; give each removal a reason a reader-facing audit can show.
- **Raw material:** `harness-local/corpus/real/fullstory-2026-11-16.json` and `live-2026-11-16.json` (the CNN item, www.cnn.com; manager count: 1 item per corpus carries these phrases), `live-2026-11-28-repaired.json`, `clean.py`, `facts/body.py`, tests `test_curated_clean_furniture.py`, `test_curated_furniture.py`; proof `harness-local/review/shots/bodycut/OPEN-ME.png`.
- **Method and tools:** red tests on a tracked minimal extract of the real CNN body (provenance), then generic rules (link-list density, UI-form phrases, short-token runs without sentence punctuation) with measured thresholds; a corpus sweep for hits and misses.
- **Independent proof:** the BodyCut proof re-rendered on lane/bodycut shows the CNN medium without furniture, and a sweep over all real corpora lists every removal by kind and host, with 0 removals of real prose found by a manager spot-check.
- **Rewritten ask:** Make the facts cleaner refuse page furniture (feedback widgets, ad-feedback forms, share bars, app/terms and topic link lists) by generic, measured signals with recorded `BodyEdit`s, proved on the real CNN body and by an all-corpus sweep with no prose lost.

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
### 2026-11-28T22:55:55+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
