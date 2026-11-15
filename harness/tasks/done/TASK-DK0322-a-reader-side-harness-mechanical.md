---
id: TASK-DK0322
title: "A reader-side harness: mechanical invariants hard, editorial report honest"
owner: "Dhruv Khatod"
branch: ""
base: "e5350e23fd614ec7e4e0de7ec438da873480a214"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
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
- 2026-11-11: Read `README-reader-gap.md`, `reader-gap-check.mjs`, `reader-gap-core.mjs`, `fromPlan.ts`,
  `+page.server.ts`, `furniture.capacity_for`, `claims.accounting_balance_of`. Extended the harness; did
  not replace it. Two new modules: `frontend/scripts/reader-gap-plan.mjs` (five mechanical invariants,
  no file system) and `frontend/scripts/reader-gap-editorial.mjs` (the report that never fails).
- Measured the five invariants against all 22 plans under `harness-local/` (11 snapshots x a4/phone):
  **zero findings**, only notes. Two rules were changed because of what these plans said:
  (a) an out-of-order row that states `deferred_from_page` is recorded, not failed (7 of 11 a4 plans
  move a picture; all of them state it); (b) the accounting check is hard for the lead only, because
  the plan publishes no segmentation for any other item.
- Invariant 3's unit is the item's first page, not `jump_in`: a section mark inside a long story is a
  passage, and the editorial half asks about it (`passage`). This came from the smoke run, which first
  reported four false reds on `doors-a4`.
- Found a real plan/reader disagreement: `mixed-day` A13 is the plan's close page and
  `placedPages` draws no sheet for it (an empty page has no item, so no page). Plan 13, reader 12.
- The reference mode's exit code is now 1 when the plan half has a finding (was always 2), so "1 means
  a mechanical finding" holds in every mode. `pages: []` and `overall: stale|incomplete` are unchanged.
- Questions Q8.1-Q8.6 in `harness-local/questions.md`; each names the option taken and how to reverse it.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/scripts/reader-gap-plan.mjs` (+ `.d.mts`) — the five invariants, no file system
- `frontend/scripts/reader-gap-editorial.mjs` (+ `.d.mts`) — the report that never fails
- `frontend/scripts/reader-gap-check.mjs` — both halves wired into the existing CLI
- `frontend/src/lib/layout/readerGapInvariants.test.ts` — 25 tests, one doctored plan per invariant
- `frontend/scripts/README-reader-gap.md` — the invariants, the report, the exit codes
- `harness-local/questions.md` Q8.1-Q8.6

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Every mechanical invariant is red on a plan that breaks it, and clean on the same plan unbroken | `cd frontend && ./node_modules/.bin/vitest run src/lib/layout/readerGapInvariants.test.ts` | 25 passed, 0 failed | the fixtures are three-page plans, so no test exercises a real composer plan |
| The five invariants do not cry wolf on the plans this repo has | `node /tmp/sweep.mjs` (scratch: `checkPlan` over every plan under `harness-local/`) | 22 plans, 0 findings, notes only | a scratch script, not a committed check; it reads the mutable slice output by hand, never at test time |
| The harness runs the real reader and produces both halves | `CHROME_BIN=... node scripts/reader-gap-check.mjs ../harness-local/plan-reader/doors-a4.json a4 estimate http://127.0.0.1:5199 --historical` | exit 2, `mechanical.verdict: mechanical-clear`, 13 sheets measured, 4 asks answered | an unbound historical reader: not a current-build verdict; the dev server on 5199 was shared with other agents in the tree |
| A plan whose pages and drawing disagree is named | same command on `../harness-local/slice/out/mixed-day/plan-a4.json` | exit 1, `plan.page-count` (13 against 12) and `plan.close-not-drawn` A13 | the cause is `placedPages` dropping a page with no item; the fix belongs to the composer or the reader, not here |
| The editorial half never returns a pass, and an unmeasured page is incomplete | `vitest run ... readerGapInvariants.test.ts` -> `the editorial report` | no `pass` in `asks`; unmeasured continuation answers `incomplete` | it cannot judge whether the words are right, whether a head is the right size, or whether a picture belongs |
| None of the three modules can read the mutable slice output | `readerGapInvariants.test.ts` -> `keeps the mutable slice output out of the modules` | no `node:fs`, `readFile` or `readdir` in `reader-gap-plan.mjs`, `reader-gap-editorial.mjs`, `reader-gap-core.mjs` | the CLI itself still writes its own pinned fixture under `harness-local/plan-reader`, and `--snapshot` copies the tree |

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
- **Current state:** The harness has both halves. Five mechanical invariants fail hard with a
  test-the-test each; the editorial report answers four questions per edition and can never fail a
  build. Gates run on this revision: `vitest run` over `readerGapInvariants`, `readerGapAudit`,
  `planContinuity`, `pinnedInventory`, `readerSnapshot` (38 passed); `svelte-check` 0 errors; two
  smoke runs against a dev server on 5199 (`doors-a4` clean, `mixed-day` red on the close page).
- **Next action:** the owner's slice round — run `npm run audit:reader` over the ring and read
  `mechanical.findings` first, `editorial.asks` second. Then decide `mixed-day` A13: a plan should
  not state a page nothing prints on.
- **PR:** none opened: six agents share this tree and the brief asked for a report, not a merge.
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
