---
id: TASK-DK0510
title: "Merge batch 3: compose the reel on the product style path"
owner: "Dhruv Khatod"
branch: "lane/merge-batch-3"
base: "34adefdf71764acb095baadb56c5a39b5aa3a34a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Merge lane/bl1 @ f312545f into lane/integration @ 34adefdf. The reel then composes with
the style the product uses, so its Watching pages fire the art routes that BL-1 built.
Done means: schema 12 with no field lost, 18/18 BL-1 parity, two identical seeds, an
explained reel diff, and at least two reel days with art routes in the reel itself.

## Non-goals

No look fixes and no taste judgement. No lane/real-days, lane/eligibility or
lane/cut-truth-build work. No change to the product compose service or to shared data.
No `make verify-fast` or `make verify-full`: the manager runs the batch gate.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The product call is `editorial()` at
  `backend/app/services/curated_compose.py:637`; it passes `style=style` from
  `load_style(self._style_name)`, default `magazine`. The reel calls the same `edit()`
  without style at `backend/app/curated/dev/review.py:599`. I read "reuse, no second path"
  as: pass one `load_style()` result as both `cut_rule` source and `style` to `edit()`.
  Schema 11 from batch 2 wins the number; BL-1 becomes 12.
- **Questions asked:** KICKOFF at `evidence/merge-batch-3/EXIT-KICKOFF.md` names three
  forks: route truth after the seed fix, port/cache ownership, and conflict-field union.
  Await the manager ruling before any product edit.
- **Beyond the ask:** Name the product call as the authority and add a focused test that
  fails when a reel plan has `art.route is None` on a day the product routes. That guard
  stops the same fallback returning after the next refactor.
- **Raw material:** `review.py:597-600`, `curated_compose.py:501,637`, BL-1's
  `APPEARANCE-PRODUCT-PATH.json` and `parity.py`, batch-2 `reel-final`, the 20 reel days
  plus `corpus/nightly`, and the eight merge conflicts from `git merge-tree`.
- **Method and tools:** git merge with field union; red test first; focused ruff, pyrefly
  and tests; heavy lock for any run over 60 s; reel with a worktree-owned cache and port;
  deterministic paint wait on `[data-primitive='text']` plus `document.fonts.ready`.
- **Independent proof:** BL-1 parity golden plus control, 18/18; two-seed hash equality;
  20-day route table with reason codes; pixel diff rows against `reel-final`, each
  explained by route; appearance ≥ 2/20 measured from the reel's own plan JSON.
- **Rewritten ask:** Merge BL-1 without losing either side's fields. Make the reel pass
  the product's style to `edit()`. Replace the shooter's sleep with a paint signal.
  Warm pictures into an owned cache, render the reel, and prove every changed row by
  route before any look review. Manager ruling 2026-11-30 extends scope to
  `flow/form_compose.py:selected_recipe` (and its test): a judge-trial drawer is admitted
  only when a form_route with that drawer states the day route's plane. `book.py` stays
  untouched. Ruling 2 extends scope to a shared admission helper in `flow/composition.py`
  plus its test and to `shoot.mjs`'s owned vite pid file; the `FlowError` stays loud for a
  recipe that declares a composition on a broken token.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner's morning paper, via the nightly reel. It must
  show the BL-1 route art on the days the product routes.
- **Plausible failure:** A merge keeps both schemas but drops a field; the reel passes a
  style yet still seeds no route; the shooter captures before paint; a pixel diff is
  blamed on a route when a cache miss caused it.
- **Falsifier:** Route assertion on `watching-2026-11-28`; parity golden and control;
  two-seed byte equality; day-by-day route and pixel table with a positive control for
  every claim of absence.

## Plan
1. Merge BL-1 into the owned worktree; union the eight conflicts; renumber schema 12.
2. Red test for the reel's style seeding; fix `review.py`; deterministic shooter wait.
3. Warm pictures, render the reel, run focused checks, write route and pixel tables.
4. Record 100% visual review notes and predicted owner notes for the 2a/2d lanes.

## Progress
- 2026-11-30: KICKOFF approved; merge committed; seed fix and shooter wait applied; red tests
  green; warm complete; nightly refusal traced to BL-1's recipe trial (QUESTION exit).
  Ruling C applied in `form_compose.py` with red test; focused tests green. Nightly preflight
  still refuses day-29 by a second path; QUESTION 2 written.

## Recall
### 2026-11-30T04:11:30+00:00 composition: RULE-006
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
- OPEN QUESTION 3: `evidence/merge-batch-3/EXIT-QUESTION-3.md` — the routed reel prints 0 real
  BL-1 composition groups on all 22 days. The brief's ≥2/20 appearance condition fails; need
  a ruling on honest reporting (A, recommended) versus adding rig days (B).

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
