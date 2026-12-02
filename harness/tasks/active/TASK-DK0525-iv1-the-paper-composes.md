---
id: TASK-DK0525
title: "IV1: the paper composes, the gate completes, and no visible defect prints"
owner: "Dhruv Khatod"
branch: "lane/iv1"
base: "e53278125a3970573a6bcaa868d16e17d8d5666c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "foundation"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

`make verify-fast` completes green on the integration tip, `make warm-compose` composes the real
nights, and the four visible defects a reader sees on 1 Dec (A4 and phone) are gone, each with a
red-first test: the page end's crash, two slow suites, the pre-existing style red, about a hundred
static errors, the plate of words, the empty exhibit cell, the coda overprint and the empty More page.

## Non-goals

No allocator or page-policy change (More's supply, band rationing, section caps), no floor-policy
change, no reader-side drawing edits (`frontend/lib/curated`), no `_PageState`/`open_page`/`_place`/
final `Page` desk assignment (NW1's reserve), no PG3 desks/plate files, no new CLI flag for the
fixture night, and no full-verification claim from this lane.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** the four visible defects come from three distinct causes: a lead
  picture that is the publisher's own words (p10), a file the shooter does not hold plus the reader's
  stated plate (p6), and two placement/fill findings (p5, p22). The two "hangs" are volume, not a loop
  (87 full book composes per day-frame; measured). Read that way because the pixels and the profiler
  said so, not the brief's wording.
- **Questions asked:** ownership of `feature_page`/`wall` (YT2), `page_parts` and the pour (NW1),
  the desk/plate files (PG3), the reader (FD1b), and whether the `worded_banner` classifier may land.
  Answers: owner deltas only; shape and metric slices were granted with exact surfaces; the classifier
  is held.
- **Beyond the ask:** the gate stops lying (root-scope static checks, one edge rule in the contracts,
  metric types that state fractions), and each base red is proved at the base before any fix.
- **Raw material:** the real nights' composed plans (`page_png` bundles), the 1 Dec A4/phone PNGs at
  100 %, `/tmp/iv1-pyrefly2.log`, the profile of one day, the corpus facts of the two named items.
- **Method and tools:** red-first tests, structural plan diffs (byte-identical bundle as the
  no-change proof), caller traces before widening a type, `harness` captures for each failure and
  lesson, records in `harness-local/agent-workflow/evidence/foundation/`.
- **Independent proof:** the composed 1 Dec bundle before/after (0 diffs for the typing slices), 129
  focused tests on the exact revision, root `pyrefly check backend/app` 0, `lint-imports` 13/0, root
  ruff over all changed files, and the five named base reds staying visibly red.
- **Rewritten ask:** make the real nights compose and the gate mean something, fixing each red where
  its cause lives, reusing the rules already stated, and refusing to call a page fixed that has not
  been looked at.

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
1. Item 1 (crash) alone: the edge rule moves to the contracts, both layers reuse it.
2. Item 3 (type-floor data + the isolation question) and item 4 (static errors), file by file.
3. Items 2 (the two slow suites), 5 (p10/p6/p5/p22 with owner deltas), 6 (fixture night).

## Progress
- 2 Dec: base e5327812. Crash named (live-2026-11-16, item ebf0f36f, printed_end 11), 122 static
  errors, both slow suites reproduced, four defects seen at 100 %.
- 2 Dec: landed 911722f0 → 12e94407 (the page end's tail keeps the body's edge rule).
- 2 Dec: landed 407a482a (three type cells clear the printer's floor) and 03f81b35 (backend/app 25 → 0,
  shape identity both ways, fractional metrics, the proof sheet's own weights).

## Recall
### 2026-12-02T14:27:55+00:00 composition: RULE-006
### 2026-12-02T14:27:55+00:00 api: none
### 2026-12-02T14:27:55+00:00 plugins: none
### 2026-12-02T14:27:55+00:00 schema: none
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
