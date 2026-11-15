---
id: TASK-DK0076
title: "Compose a page with a grid solver"
owner: "Dhruv Khatod"
branch: ""
base: "02d5a31cef507690c97790f4f3e690bbfa2de9f8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0075"]        # plus looks T3 and "Why here?" T5 once those tasks exist
created: "2026-10-30"
updated: "2026-11-01"
---

## Goal

Add a solver arrangement engine behind the existing arrangement boundary. It
searches block spans and *Automatic* looks beyond the six fixed recipes, under
a node budget, so a section is not limited to the recipes. Determinism, the
page contract and the "why is this here?" answer all survive. The recipe
engine stays the default and the seed set.

Design: `docs/looks-and-arrangement-design.md` §9 (engine), §10 (reasons),
§13 (performance budget), §14 (tests). This task is T6 of that design's main
track. The other tasks of that track are TASK-DK0091 (facets), TASK-DK0092
(facets on the frontend), TASK-DK0093 (looks), TASK-DK0094 (look and width
choice) and TASK-DK0095 ("Why here?").

## Non-goals

- Not a replacement for the recipe engine: recipes stay the default, the seeds
  and the tie winner.
- No new looks, facets or measurement here: they are T1–T3 of the design.
- No authoring UI: look and width controls are T4; the "Why here?" popover is
  T5. This task ships the `arranged` reason in the API only.
- No change to the page contract, `sheet.py` or `_fit_section`'s behaviour.
- No authored areas or 2D rectangle cursor (design §16.9), and no CP-SAT
  (design §16.10).
- No whole-paper search: per section, on the carried sheet (ADR-0032).
- No unbounded search and no wall-clock limit.

## Definition

- **Beyond the ask:** keep the edition explainable and calm. The `arranged`
  reason names the engine and the deciding objective term with its margin.
  The same reason is given for recipe sections, so recipe pages are explained
  too (today nothing explains an arrangement). An Automatic look changes only
  when it keeps an item or closes ≥ 3 rows, so the paper does not reshuffle
  every morning. Determinism never depends on time: budgets are counts.
- **Raw material:** `docs/looks-and-arrangement-design.md` §2, §7, §9, §10, §13;
  `docs/composer-design.md` §5, §5.1, §16, §18; `docs/ARCHITECTURE.md` §1;
  ADR-0032 (carried sheet, benchmark shapes), ADR-0033 (budget shed, costs);
  `backend/app/composition/plan.py` (`solve`, `_enforce_contract`),
  `walk.py` (`_fit_section`, `_walk_section`), `arrange.py` (`candidates`,
  `honours_roles`, `score`), `services/compose.py` (`_reason`, the write path).
  Recall: lesson 120b6cb4 (role pairs are hard rules before scoring),
  RULE-006.
- **Method and tools:** an `Arrangement` value (spans + looks + engine) is
  the boundary; the solver returns choices and `_fit_section` does all
  placing. Seeded neighbourhood search: recipe seeds first, single-change
  neighbours in fixed order, a light-model probe that skips hopeless
  neighbours, a walk for each survivor. Hand-written, no new dependency.
  Budgets: walks per section, walks per paper, probes per section. When a
  budget runs out, keep the best so far (owner decision, 2026-11-01). The
  solver runs implicitly, only where a layout leaves a choice open (owner
  decision, 2026-11-01).
- **Independent proof:** golden placement rows for a fixed pool, three runs on
  each of two machines, byte-identical; the contract gate on every node in a
  test hook and on every winner in production; `test_solver_never_worse_than_recipes`;
  `test_search_matches_exhaustive_on_small_sections` (exhaustive search as the
  oracle on sections of ≤ 4 blocks, ≥ 95% match);
  a forced one-node budget test; a legacy-layout test that proves the solver
  never runs and the golden file is unchanged; `bench_compose_solver` on the
  ADR-0032 and ADR-0033 shapes holding **≤ +50% and ≤ 1.5 s** against a
  re-measured recipe baseline (owner decision, 2026-11-01).
- **Rewritten ask:** behind the arrangement boundary, add a deterministic,
  count-budgeted, seeded neighbourhood search over spans and Automatic looks,
  verified by the existing walk and objective, never worse than the recipes,
  explained by an `arranged` reason on every placement, running only where the
  layout leaves a choice open, and within +50% / 1.5 s on the largest shape.

## Budget
- max_attempts: 3
- max_duration: 8h
- max_tool_calls: 120

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. **Baseline.** Re-measure the recipe engine on the ADR-0032 shape (24
   sections / 51 items) and the ADR-0033 shapes; record p50/p95. The +50% and
   1.5 s limits are computed from this number.
2. **Boundary.** Introduce `Arrangement(name, spans, looks, engine)` in
   `arrange.py`; `candidates()` returns recipe arrangements; `solve()` keys on
   `(len(dropped), score, index)` exactly as today. No behaviour change: the
   golden file is byte-identical (commit on its own).
3. **Trigger.** `needs_solver(section)`: a block with `look: "auto"` allowing ≥ 2
   looks, or a `width` no recipe honours. Legacy layouts return false.
   Test: `test_solver_only_runs_with_open_choice`.
4. **Solver module.** `backend/app/composition/solver.py`: seeds (recipes that
   honour roles and widths, default looks), neighbour generation in fixed
   order (span step, next allowed look, band break; one change each), the
   probe (cached heights + band packing → lower bound on `(dropped, fill)`),
   walks of survivors, move to the better neighbour, stop at a local optimum
   or a budget. Solver indices start at 6, so a tie goes to a recipe.
5. **Automatic look gain.** An Automatic block leaves its default look only on
   fewer drops or ≥ `AUTO_LOOK_MIN_GAIN_ROWS` (3) rows of fill.
   Test: `test_auto_look_needs_min_gain`.
6. **Budgets and fallback.** `SOLVER_NODES_PER_SECTION` (48),
   `SOLVER_NODES_PER_PAPER` (384), `SOLVER_PROBES_PER_SECTION` (2 000),
   module constants, not reader settings. When a budget runs out, keep the best
   so far → `fallback: "budget"`. When no seed honours the widths, use the
   recipes without widths → `fallback: "infeasible"`.
7. **Reason.** `solve()` records, per section, the engine, arrangement name,
   deciding term (the highest-weight term where the winner beats the best
   seed), margin and fallback. `services/compose.py` appends
   `{kind: "layout", code: "arranged", params: …}` to every placed item;
   recipe sections get `engine: "recipe"`. Contract test for the new code.
8. **Determinism.** Golden plans; three runs; the CI machine and a local
   machine compare a hash of the placement rows. No dict order, no clock, no
   randomness in `solver.py` (a lint-style test greps for `time`/`random`
   imports).
9. **Benchmark and calibration.** `bench_compose_solver` with every section
   Automatic (worst case). Tune the budgets until the limits hold; record the
   values and numbers in the ADR.
10. **ADR.** Draft `docs/adr/00NN-arrangement-engine.md` (gated tier:
    `backend/app/composition/`); `COMPOSER_VERSION` → 9; amend
    `docs/composer-design.md` §5.1/§18 when the ADR is accepted.
11. Gate: `harness task update TASK-DK0076 --status READY_FOR_REVIEW --full`
    (the OpenAPI reason schema changes).

## Design and alternatives

Full comparison: `docs/looks-and-arrangement-design.md` §9 and §17. Summary
of the decisions this rewrite changes against the first draft of this task:

| First draft | Now | Why |
|---|---|---|
| CP-SAT as the verdict | Hand-written seeded neighbourhood search; CP-SAT is a later option (D5) | No measurement justified ~50 MB plus a protobuf pin; `score` is procedural (jumps, continuations, budget sheds), so a CP model is an approximation that still needs a walk. The search space per section is small. |
| The solver returns placements | The solver returns an `Arrangement`; `_fit_section` places | One placement engine; jumps, cuts and continuations cannot drift. |
| Over budget → recipe | Over budget → best so far | Owner decision; seeds go first, so it is never worse and stays deterministic. |
| "The why panel must render it" and also "no UI" | API reason here; the popover is T5 | Removes the contradiction. |
| Whole paper or per section (open) | Per section (D6) | ADR-0032's carried sheet; whole-paper search is exponential. |
| When does it run? (unstated) | Implicitly, only where the layout leaves a choice | Owner decision; legacy papers stay byte-identical. |

Tools compared: OR-Tools CP-SAT (deterministic with one worker and
`max_deterministic_time`; large; approximate objective), z3 (`rlimit`
deterministic; constraints here are numeric, so its expressiveness buys
little), `rectpack` (packs rectangles, does not compose; rejected),
hand-written search (no dependency, exact objective through the walk, literal
node budget; chosen).

## Open decisions

None. On 2026-11-01 the owner delegated the remaining decisions ("you decide,
with reasoning"). They are recorded with their reasons in
`docs/looks-and-arrangement-design.md` §18:

- D4: the solver chooses among authored choices (spans, Automatic looks, band
  breaks inside the authored order); it never packs freely.
- D5: no new dependency now. Revisit CP-SAT only when
  `test_search_matches_exhaustive_on_small_sections` falls below 95%, the
  §13 limit cannot be met, or authored areas land.
- D6: per section, on the carried sheet (ADR-0032).
- D1–D3 (block width is a reader control; additive schema-3 keys; facets
  frozen on the placement) shape T1 and T4, not this task.

## Progress

- 2026-10-30: recorded as the owner's "later" task after the design round in
  TASK-DK0075. Nothing implemented.
- 2026-11-01: design round with the owner. Decisions: looks are a new
  capability (`docs/looks-and-arrangement-design.md`, draft); the look lives
  on the block with a source-card shortcut; the solver runs implicitly where a
  layout leaves a choice; over budget keeps the best so far; compose limit
  +50% and 1.5 s on the largest ADR-0032 shape; nice-to-haves (new source
  types, more looks, authored areas, CP-SAT, stability, pins) recorded in the
  design §16. This task rewritten as the design's T6.

## Recall
### 2026-11-01T16:07:28+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts

- `docs/looks-and-arrangement-design.md` (draft, for owner review).
- To come: `backend/app/composition/solver.py`, the arrangement-engine ADR,
  `bench_compose_solver` results.

## Claims

- kind: criterion_met
  criterion: The solver's boundary, search, budgets, fallback, reason,
    determinism rules and performance limit are recorded before any code.
  evidence: "## Definition" and "## Plan" above; design §9, §10, §13, §14.

## Blockers

- ADRs 0038–0042 were accepted on 2026-11-01, so the design is no longer a
  blocker. This task waits on TASK-DK0093 (new looks) and TASK-DK0095 ("Why
  here?") landing first: without Automatic looks the solver has only spans to
  vary.

## Terminal Status

- **Current state:** BACKLOG. Plan rewritten; no ADR, no code.
- **Next action:** owner reviews `docs/looks-and-arrangement-design.md`;
  then create tasks T1–T5 with `harness task new` and gate the design doc
  (`--docs-only`).
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
