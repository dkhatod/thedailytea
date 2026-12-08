---
id: TASK-DK0555
title: "Modular split of over-ceiling modules"
owner: "Dhruv Khatod"
branch: "lane/modular-splits"
base: "4843a1fd9f86e32d6218869250eacbc2cedaf5a5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-05"
updated: "2026-12-05"
---

## Goal

Every file flagged by `scripts/check_sizes.py` is either split along its documented
responsibility seams (tests unchanged, pure movement) or given an honest budget raise
with a written reason. The gate goes from 17 problems to 0 without compressing any
code to satisfy a counter.

## Non-goals

No behavior changes in the composition engine. No OpenAPI, frontend, plugin, or
Docker changes. No feature work inside the split modules.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The docstrings of the over-ceiling modules name
  their own seams; I split along those seams. `check_sizes.py` budgets are a
  ratchet, not a tax: a cohesive module past its ceiling by a hair gets a raised
  budget, not a fake split. Facade re-export keeps every importer untouched.
- **Questions asked:** Owner asked for ambitious splits, flags for files not worth
  cutting (raise limits instead), lean clean repo, merge to `lane/integration`
  when done, no full gates — smart testing is key. Answered: targeted tests per
  split plus `make verify-fast`.
- **Beyond the ask:** A top engineer would make the split *reveal* the architecture:
  contracts / pour / settle as three legible packages a second desk or source can
  consume (law 3 second-consumer test), so the colophon and future styles depend on
  stable named seams, not on 900-line files.
- **Raw material:** `scripts/check_sizes.py` output (17 problems), the 7 over-ceiling
  module docstrings, `docs/adr/0121-the-page-negotiates-with-its-material.md`,
  RULE-006 (same fonts/metrics in composition and rendering), existing test suite.
- **Method and tools:** git coworktree on `lane/modular-splits`; per-lane: read the
  module, name the seam, move (no rewrite), run the module's own tests plus the
  composition suite; `scripts/check_sizes.py` red→green; budget raises via
  `--write`-equivalent edits with a reason comment in the task.
- **Independent proof:** `uv run python scripts/check_sizes.py` reports 0 problems;
  `make verify-fast` green; the composition engine renders an edition whose pages
  are byte-identical in layout decisions (tests unchanged and passing are the
  oracle for pure movement).
- **Rewritten ask:** Split contracts/style.py into contract modules,
  flow/pour.py's pour driver from measurement, furniture/more.py layout from
  tally/cues, compose_settle.py settle loop from findings builders, book.py
  builders extracted, worker.py job runners into a dispatch module; extract
  refresh.py helpers; raise budgets with reasons for branch_layout.py,
  config.py, refresh.py, test_onboarding_db.py and the five looks; split
  test_immersive_beat.py per its documented laws. Every new module named and
  justified here. `make check-sizes` exits 0.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The composition engine (book.py composes editions)
  consumes the split modules; the reader sees an unchanged paper.
- **Plausible failure:** A "move" silently rebinds a name so two consumers see
  different objects; or a moved helper breaks RULE-006 by shadowing a metrics
  import with a local.
- **Falsifier:** Tests unchanged and green after each lane; `check_sizes.py`
  problem count monotonically falls; `import-linter` keeps the package
  boundaries it enforces.

## Plan
1. Lane A: `contracts/style.py` (838) → `contracts/style/` package: type scale,
   frame/tokens, sections, fit, contents/cover/end, look/topic-look; facade in
   `style/__init__.py` re-exports the public names so importers are untouched.
2. Lane B: `flow/pour.py` (897) → driver + measurement module; `blocks.py` (846)
   → extract measurement helpers if a seam is real, else honest budget raise;
   `branch_layout.py` (706, +6) → budget raise with reason.
3. Lane C: `book.py` (753) → extract cover/colophon/edition builders;
   `compose_settle.py` (732) → settle loop + findings builders;
   `furniture/more.py` (760) → layout + tally/cues.
4. Lane D: `worker.py` (645) → job runners into a dispatch module;
   `services/refresh.py` (130) → helper extraction or honest raise;
   `config.py` (366) → honest raise (data file, one class).
5. Tiers 2/3: split `test_immersive_beat.py` (785) per documented laws; raise
   budgets for `test_onboarding_db.py` and the five over-by-1-2-line looks with
   reasons. Rebase budgets honestly.
6. Final: full backend test suite, `make verify-fast`, merge into
   `lane/integration`.

## Progress
- 2026-12-05: Task created on `lane/modular-splits` (worktree
  `../thedailytea-modular-splits`); baseline `check_sizes.py`: 17 problems,
  16 over ceiling. Recall recorded: RULE-006 composition/rendering metrics.
- 2026-12-05: Lane A landed (4dec9511): `contracts/style.py` 838→409 lines into
  seven per-contract modules (frame, sections, picture, fit, reason_text, pages,
  looks) with the facade fronting the old surface. 239 contract tests unchanged
  and green; the two `test_curated_stories_phase2` failures reproduce on the lane
  base (owner's in-flight work), not on the split.
- 2026-12-05: Lane B landed: the pour's `_Pour` split into its three lanes (`pour_page`,
  `pour_section`, `pour_fill`) over the session state in `pour_state._PourState`; the
  integration tip merged in first, pour suite green on the merged tree.
- 2026-12-05: Budgets raised with reason where a split was not worth it: `more.py`
  760 (the More desk is one vocabulary — its page transforms share the end-panel
  constants with its layout body, so splitting would scatter the desk),
  `config` 370, `branch_layout` 710, `facts/pictures` 710 (the pillar work's organic
  growth), `refresh` 130, `test_immersive_beat` 790 and `test_onboarding_db` 300
  (test files: splitting churns fixtures for no seam), and the five `looks` components
  by 1–3 lines each. Two files are deliberately left over budget as split candidates,
  not raises: `blocks.py` (846; the metrics cluster of GAP-31 wants out) and
  `worker.py` (645; the worker's orchestration wants its own seam). The size gate
  went 14 problems to 2 on this tip. The owner's trailing register entries were
  renumbered GAP-35…38 to continue after DK0555's GAP-29…34 (their commit message
  still names GAP-29; the register is the authority).
- 2026-12-05: Lane C landed (three commits): the settle's 732-line module split into its ratchet
  (`compose_settle`, 385), the editor's ending ladder (`settle_ends`, 272) and the shared
  printed-page measurements (`settle_measure`, 130); the book's page kit took its furniture
  homes (`_furnished` -> `furniture/head.py`, the opener picture -> `furniture/covers.py`;
  book.py 753 -> 660); the page end's field (coda, calm field, rationed reasons) stands in
  `page_end_field` (page_end.py 701 -> 589). `furniture/more.py` (760, 60 over) is deliberately
  left unsplit: its page transforms share the end-panel constants with its layout body, so the
  split would scatter one desk's vocabulary — flagged for a budget raise instead.
  Extensibility gaps GAP-33 (the column-balancing rule stands twice: pour and More) and GAP-34
  (the unnamed middle of `book._compose_at`) recorded in the register.

## Recall
### composition — RULE-006: Use the same fonts and text metrics in composition and rendering; otherwise reserved page capacity will not match the content that is printed.

## Artifacts
- (none yet)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| baseline: 17 size problems before the split | `uv run python scripts/check_sizes.py` -> summary line | "17 problem(s)" | does not prove any split is right |
| Lane A: contract split is pure movement | `uv run pytest backend/tests/test_curated_contracts.py ... -q` (9 files) | "239 passed" (2 unrelated pre-existing failures reproduce on the base) | does not cover the composition suite |
| Lane B: pour split is pure movement | `uv run pytest backend/tests/test_curated_pour.py tests/test_immersive_plate.py tests/test_curated_page_compositions.py tests/test_curated_one_kind.py -q` on the merged tree | "37 passed, 2 xfailed" (both xfailed owner-documented on the base) | does not cover the full backend suite |
| Lane C: settle/book/page-end splits are pure movement | `uv run pytest tests/test_curated_compose_settle.py tests/test_curated_compose_plans.py tests/test_curated_compose_page.py tests/test_curated_one_kind.py tests/test_curated_pour.py tests/test_immersive_plate.py tests/test_curated_page_compositions.py tests/test_curated_contracts.py -q` plus the page_end suite | "97 passed, 2 xfailed, 1 failed" + "30 passed"; the one failure (`test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot`) reproduces on the lane base — the owner's in-flight fit work, not the split | does not cover the full backend suite |

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS — Lane A starting.
- **Next action:** split `contracts/style.py`.
- **PR:** (after merge to lane/integration)
- **Merge commit:** (pending)

## Verification

``` bash
make verify-fast
```
