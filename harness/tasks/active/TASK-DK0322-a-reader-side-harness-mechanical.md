---
id: TASK-DK0322
title: "A reader-side harness: mechanical invariants hard, editorial report honest"
owner: "Dhruv Khatod"
branch: ""
base: "e5350e23fd614ec7e4e0de7ec438da873480a214"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "testing"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

One harness that draws the **real reader** from a **pinned** plan and separates two kinds of finding: **mechanical
invariants that fail hard**, and an **editorial report** a human judges.

## Non-goals

- A parallel renderer. `Reader.svelte` → `EditionPage.svelte` is the surface; `/workbench/plan` is the route that feeds it.
- Reading `harness-local/slice/out/` directly — it is mutable and has produced three wrong numbers this session.
- Turning editorial judgement into a pass/fail. Whether a page invites a reader is not an assertion.

## Definition

**Reading.** Proposed by the owner's agent, and it matches what this session learned the hard way: *"build around the real
reader, with hard failures only for defensible mechanical invariants and an honest, page-level editorial report … reuse the
project's existing reader and browser-test infrastructure rather than create a parallel renderer or depend on mutable shared
plan files."*

Every clause has a scar behind it: the reader-vs-surface distinction came from a review that judged a dev renderer; the
mutable-artifact rule came from a page count that changed under a reviewer (11 → 12), a manifest read one build late, and a
`15 of 45` that compared two shapes.

**Assumptions.** (1) **Pin the input**: build the plan in-process (or copy an artifact) into a temp directory, and record in the
report header `material_sha256`, the plan digest, the shape and the revision. `backend/tests/_artifacts.py` is the binder that
already does this for the backend side. (2) **The invariants are mechanical** — each one is a fact, not a taste, and each has
already been violated at least once. (3) **The editorial report is prose per page**, and it is not allowed to fail a build.

**Mechanical invariants (fail hard, with the page named).**

1. **No page over its box** — `over_px` within tolerance, every page (`over-box` is currently true on 4 of 8 shapes).
2. **Plan grid == drawn grid** — columns, gutter and measure per page, computed from the browser.
3. **A paragraph prints once per page** — for each continued block, the parts' lines sum to the whole and no page draws it
   in full twice (`DK0321` is the live defect; `planContinuity.test.ts` is the red test that catches it).
4. **Every block is accounted** — printed ∪ excluded ∪ held ∪ unresolved covers the item's body: `MISSING` empty.
5. **A page's head names the piece it opens** — `head[0] == segment.title` when it opens one.
6. **Reading order is non-decreasing**, with any exception a recorded code.
7. **The plan's page count equals the drawn page count**, and `pages_that_fit == pages`.

**The editorial report (never fails a build).** Per page: role, fill (used/room and %), the piece it opens, devices,
whether it is a tail, and — in the reviewer's three terms — **does the opening invite**, **does a continuation leave a hole
following material could have filled**, **is a short page a stated choice**. Plus the day's holds and briefs, so the report
says what the paper could not fit.

**Ambition.** Goal beyond the goal: a page's quality becomes something a person reads in one screen and a machine can only
refute on facts — and no number in the report can drift from the drawing it describes.

**Rewritten ask.** Build the harness: pinned plan → `/workbench/plan` in the browser (patchright/CDP, the probes already
exist) → mechanical invariants emitted with the page and the numbers that broke them → editorial report per page. One command,
one artefact, a report header that names its inputs.

**Falsifiers.**

1. The report header names the plan digest, material digest, shape, revision and pass; the same command twice yields the same
   header (the pin works).
2. Each of the seven invariants **fails** on a plan that breaks it — paste one red per invariant (that is the guard's proof,
   not the invariant's).
3. The editorial report renders for all four snapshots at A4 and phone, and a page with a known hole reads as a **hole** in the
   report, not as a pass.
4. `planContinuity.test.ts` (the reviewer's red test) is **adopted, not weakened** — it stays red until `DK0321` lands.
5. Nothing reads `harness-local/slice/out/` at test time; a run with that directory absent still produces a full report.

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

1. Pin the input; reuse `_artifacts`/`probe-dom`/`stance-dom` machinery; drive `/workbench/plan`.
2. Emit the seven invariants with page + numbers; prove each one red on a breaking plan.
3. Emit the editorial report per page and for the day; adopt `planContinuity.test.ts` as-is.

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
