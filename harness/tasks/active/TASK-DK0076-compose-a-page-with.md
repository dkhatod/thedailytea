---
id: TASK-DK0076
title: "Compose a page with a grid solver"
owner: "Dhruv Khatod"
branch: ""
base: "02d5a31cef507690c97790f4f3e690bbfa2de9f8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0075"]        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-30"
---

## Goal

Let the composer place items into authored page rectangles with a constraint
solver, so an edition is not limited to the six fixed recipes — while
determinism, the page contract and the "why is this here?" answer all survive.
Backlog: this is not scheduled, and nothing here is built until TASK-DK0075
decides the arrangement vocabulary.

## Non-goals

- Not a replacement for the greedy planner: it stays the default and the
  documented fallback.
- No UI in this task; the authoring surface is TASK-DK0075's decision.
- No new item types, no change to measurement, no change to the page contract.
- No unbounded search: a solver run that exceeds its node budget falls back.

## Definition

- **Beyond the ask:** keep the edition explainable. A solver that produces a
  better page but cannot say why violates the *Transparent* principle, so the
  placement reason must name the solver and the constraint it satisfied. Also:
  determinism must not depend on wall-clock time — a time limit makes the same
  paper compose differently under load.
- **Raw material:** `docs/composer-design.md` §5 (the objective and its weights),
  §18 ("the exact arrangement candidate set per section shape" is explicitly left
  to the builder); `docs/ARCHITECTURE.md` §1 (Finite, Transparent, Composed);
  `backend/app/composition/arrange.py` (`candidates`, `score`, `honours_roles`),
  `layout.py` (`_walk_section`, `_fit_section`, `_enforce_contract`),
  `page_contract.py` (the grid rules a solver output must satisfy).
- **Method and tools:** encode the grid as a constraint model — non-overlap,
  span bounds, reading order, authored furniture rows — with the existing
  `score` as the objective. Compare OR-Tools CP-SAT (practical, deterministic
  with one worker and a fixed model), z3 (expressive, slower to model) and a
  hand-rolled backtracking packer before committing to a dependency.
- **Independent proof:** golden-file page plans for a fixed pool across repeated
  runs and two machines; the existing contract gate on every produced plan; a
  benchmark showing a budget of 24 pages stays within the compose latency
  budget; a fallback test where the solver is forced over budget.
- **Rewritten ask:** add a solver-based arrangement engine behind the existing
  arrangement boundary, deterministic under a node budget, explainable in the
  placement reasons, with the greedy planner as default and fallback.

## Plan

1. Freeze the arrangement boundary: the solver consumes a section's blocks and
   their measured heights and returns placements — no change to `sheet.py`.
2. Model the page: rectangles, non-overlap, span bounds, furniture rows,
   reading order; validate every solver output with the existing page contract
   before it is kept.
3. Determinism harness: fixed seed, single worker, **node budget** (never a
   clock), stable tie-break order, golden-file plans.
4. Explainability: a placement reason that names the solver and the constraint;
   the "why" panel must render it.
5. Fallback: over budget or infeasible → the greedy planner, recorded on the
   plan (`candidate`), never a failed compose.
6. Benchmark on the ADR-0033 shapes, then decide the dependency.

## Design and alternatives

| Option | Library | Pros | Costs |
|---|---|---|---|
| CP-SAT | `ortools` | industrial-strength, handles grid + objective directly, deterministic with 1 worker | ~50 MB dependency; a new model to debug when a page is wrong |
| SMT | `z3-solver` | very expressive (aesthetic constraints as logical rules) | slower to model, harder to explain "why this layout" |
| Packing heuristics | `rectpack` | tiny, fast | it packs rectangles, it does not compose a newspaper; no objective |
| Hand-rolled backtracking | none | no dependency; fully explainable; easy to bound | we own the search quality, and it will be worse than CP-SAT |

**Verdict (to confirm):** CP-SAT, behind the arrangement boundary, with the
hand-rolled planner as fallback. z3 is the fallback if constraints turn out to be
logical rather than numeric; `rectpack` is the wrong tool.

**Determinism traps to write down:** no wall-clock limit (use nodes); one worker;
fixed seed; ties broken by authored order then item id; the model must not depend
on dict iteration order; the fallback must trigger on a reproducible condition
(iteration count), not on elapsed time.

## Open decisions

1. Does the solver choose among *authored* arrangements (fills a template) or
   invent the geometry (free packing)? The first is explainable and bounded; the
   second is the "freedom" idea and needs a design answer first.
2. Is a new dependency acceptable under the *Lean* principle for this, or is the
   hand-rolled packer the ceiling?
3. Where does the solver sit — per section (current `solve` loop) or over the
   whole paper at once? Whole paper is a much bigger change to `solve`.

## Progress

- 2026-10-30: recorded as the owner's "later" task after the design round in
  TASK-DK0075. Nothing implemented.

## Artifacts

- None yet. Blocked on TASK-DK0075 (arrangement vocabulary) and the owner's
  answers above.

## Claims

- kind: criterion_met
  criterion: The idea, its determinism and explainability requirements, and its
    library options are recorded before any code exists.
  evidence: "## Design and alternatives" above.

## Blockers

- TASK-DK0075 must decide the authoring vocabulary first.
- The three open decisions above.

## Terminal Status

- **Current state:** BACKLOG. Not scheduled by the owner; no ADR, no code.
- **Next action:** after TASK-DK0075's ADRs are accepted, answer the three open
  decisions and gate this task with its own ADR.
- **PR:**
- **Merge commit:**
