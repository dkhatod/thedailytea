---
id: TASK-DK0510
title: "Merge batch 3: compose the reel on the product style path"
owner: "Dhruv Khatod"
branch: "lane/merge-batch-3"
base: "34adefdf71764acb095baadb56c5a39b5aa3a34a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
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
| The reel uses the product's style-bearing edit call | `review.py:597-605`; `APPEARANCE-PRODUCT-PATH.json`; reel bundles | one `load_style()` object supplies cut_rule and style; 19/22 step-2 routes stamped | The 05:30 job itself at this tip |
| BL-1 layers print on real data | `POSITIVE-CONTROL-TIP-*.png`, `FINAL-TABLE.json` | 3/24 days draw 9 primitives; crops opened at 100% | ≥2 grab days at final tip (only 1 draws) |
| The 24-day reel is complete and deterministic | `reel-run-tip.log`, `shoot-failures.json`, two-seed nightly JSONs | rc 0, 0 missing pictures, equal bytes under seeds 0/1 | Other days' seed independence at final tip |
| Day-29 one-page blocker is gone | `reel-final-tip/day-2026-11-29.json`, PNGs | 10 A4 / 14 phone pages, 47 item ids, 10 pictures | Root cause line of the eligibility route change |
| Generated drift is cleared | `export_tokens.py`, `dev.skeleton`, `gen_schema_doc --check` | rc 0; two previously red IDs pass | Browser CSS regression sweep |
| Focused checks on final tip | `final-key-tests.log` | 7/7 key IDs pass, rc 0 | Broad 142-file sweep (timed out under contention); full gate; manager runs it |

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
- BL-1 parity golden/control are 0/18 on the merged tip with frozen 7894e177 fixtures; all
  step-1 diffs are findings-only (batch 2 score params), step 2 adds accepted real-days labels.
  Manager must decide whether to refresh the oracle.
- Edition-1: nightly day-28 has no `next[]` rows; day-29 stores 2 FUTURE schedule entries
  (4 and 5 Dec) that the real-days adapter keeps as `programme` at
  `facts/adapters/anilist.py:71,77`; at step 2 they printed as aired on a one-page false
  binge. Final tip routes `news.front`, so no false aired page prints, but the adapter line
  remains a latent blocker (`NIGHTLY-ENTRIES-FINAL.json`, `EXIT-EVIDENCE.md`).
- Only 1/10 grab days draws BL-1 layers at the final tip; the step-2 target of ≥2 grab days
  is not met. Named gate: `editor/eligibility.py:37` via `editor/select.py:118`.
- Out of scope: AniList items desk=news on 18/24 days; BBC/Vox videos under Watching;
  `1 min` More rows; art-director rejects in `SELF-REVIEW.md`.

## Terminal Status
- **Current state:** READY_FOR_REVIEW (focused checks only; no verify-fast/full in this lane)
- **Next action:** manager reviews `EXIT-EVIDENCE.md` and the positive-control crops, then
  fast-forwards lane/integration and runs the single batch gate.
- **PR:** none opened by this lane
- **Merge commit:** `53a36e66` (final tip of four accepted merges + ruled fixes)

## Verification

``` bash
# Focused, each call under 540 s; exact logs in harness-local/agent-workflow/evidence/merge-batch-3/
sh evidence/merge-batch-3/select_focused.sh <worktree>   # 142 files / 50 modules
python evidence/merge-batch-3/run_all_parallel.py        # six chunks, -n 4, heavy lock per chunk
PYTHONHASHSEED=0/1 python evidence/merge-batch-3/two_seed_nightly.py --out ...
uv run python scripts/edition_reel/reel.py warm/run --days $(cat evidence/merge-batch-3/reel-days-step2.txt)
uv run ruff check <8 touched files>; uv run ruff format --check <8 touched files>
uv run pyrefly check <8 touched files>; make check-sizes
# gate: harness task update TASK-DK0510 --status READY_FOR_REVIEW --skip-verify
```
