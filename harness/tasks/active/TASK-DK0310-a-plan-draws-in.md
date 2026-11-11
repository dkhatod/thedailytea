---
id: TASK-DK0310
title: "A plan draws in the real reader"
owner: "Dhruv Khatod"
branch: ""
base: "ee785d8f23c17387bfd58b1a242a5e65fdee6d21"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

An intent **plan** draws in the **production reader**. A dev route reads a plan file, adapts it to the reader's model, and
`Reader.svelte` renders it — so the new engine's paper can finally be looked at in the product's own reader, not only in the
slice surface.

## Non-goals

- Replacing the composer. Nothing composes editions; nothing writes to `editions`.
- A migration, a new column, or an API change.
- Drawing a *stored* edition's plan (that is the second-edition-type step, and it waits on this adapter).

## Definition

**Reading.** The reader already models what a plan needs, which is why this is smaller than it sounds:

| reader type | what it holds | plan equivalent |
|---|---|---|
| `PageGeometry` | `page, columns, gutterPx, widthPx, heightPx, contentWidthPx, contentHeightPx, contract?` | the page box + `pages[].grid` |
| `Placement` | `page, row, col, colSpan, rowSpan, lines, sectionKey, blockKey, role` | a page's rows and regions |
| `TypeSpec` | `family`, px per role | the stance's step tokens |
| `Reason` | `{kind, code, params}` | already the plan's shape |

And the pattern for reading a local artifact exists: `frontend/src/routes/workbench/+page.server.ts` reads a file with
`readFile`, guards on `import.meta.env.DEV`, and narrows untrusted JSON with `toEdition`.

So: **one adapter** (`lib/layout/fromPlan.ts` or beside `adapt.ts`) plus **one dev route**, and the plan draws in the real
reader. `harness-local/slice/out/<snapshot>/plan-a4.json` is the input; no compose call, no network.

**Assumptions.** (1) The reader is the product's reader — `Reader.svelte` → `EditionPage.svelte` — not the slice surface. (2) The
adapter is **pure** and unit-tested, like `adapt.ts`: it maps, it does not guess. (3) Where the plan lacks a field the reader
needs (a row's `lines`, a `sectionKey`), the adapter **derives it from the plan's own data or says it cannot** — it must not
invent geometry, because a fabricated row height is the class this codebase has been deleting all cycle.

**Ambition.** Goal beyond the goal: the new engine's paper is reachable through the product's own surface, so the next question
("does it read better?") can be answered by looking instead of by reading a plan.

**Rewritten ask.** Write the adapter and the dev route: read a plan, produce `EditionPageData`, render `Reader.svelte`. Then
prove it on the four snapshots at A4 and phone, and put the two papers side by side — the legacy edition's route and this one —
so the owner can compare the same day.

**Falsifiers.**

1. `plan-a4.json` for `long-read` renders in `Reader.svelte` with the plan's page count, and every page's **columns, gutter and
   measure** match the plan's `pages[].grid`.
2. The adapter is **pure and unit-tested**: a plan → DTO test, and a test that a plan missing a field the reader needs produces
   a stated refusal, not a fabricated value.
3. Nothing composes and nothing writes: no `editions` row, no `edition_items`, no API call. The route is `DEV`-only and says so.
4. The four snapshots render at A4, and at phone width where the plan exists.
5. The comparison is stated: what the new paper shows that the legacy one does not, and what it lacks.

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

1. Read `adapt.ts`, `types.ts`, `EditionPage.svelte` and the workbench route; list the reader's required fields.
2. Write the pure adapter from a plan; unit-test it, including the refusal case.
3. Add the DEV route, render the four snapshots, and write the side-by-side comparison.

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
