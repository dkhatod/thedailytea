---
id: TASK-DK0505
title: "Widen the block language with a layer node and effects"
owner: "Dhruv Khatod"
branch: "lane/bl1"
base: "7894e1777a19bf5a69cd806c85f74668e3e69d12"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Widen the curated block language with a `layer` node and four closed effects, express Anime r7 as style data, and delete the three hand-drawn watch-drawer modules while keeping the base engine's rig3 PagePlans as the parity oracle. A new look becomes a block-and-token file; the drop cap is a type role; the Watching reel still shows a reason for its look.

## Non-goals

This lane does not build News r4 or B-FIELD (BL-2 and BL-3), does not change the episode-range fact model, does not run `make verify-fast` or `verify-full`, and does not merge or open a pull request. It names range and band-height bindings as data for the later fact lane.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** RULING-DESIGN wins and the owner accepted the owner line, drop cap included. Anime r7 is a frozen look: parity, not polish. The golden is the clean base worktree's own r7 plans on the rig3 days, A4 and phone. Schema number 12 is mine; Score took 11. The manager's 2026-11-30 note binds the episode label to a typed fact path in style data and keeps band height a style value fed by a fact, so a later typed episode range lands as data; no Python format string assumes one episode.
- **Questions asked:** KICKOFF and DESIGN were skipped because the brief marks them approved. No new material fork at framing. If a stated fact fails (port, base sha, corpus) I exit with a QUESTION before changing the contract.
- **Beyond the ask:** Prove that a new look needs style rows only by running the FRICTION/split-diff probe on a block-defined variant, not by asserting it in prose.
- **Raw material:** Contracts `style.py`, `page_plan.py`, `form_recipe.py`, `form_route.py`, `form_marks.py`; `flow/{block_layout,blocks,form_anime,form_geometry,form_render,form_compose,book,form_method}.py`; `styles/magazine/*.json`; the clean base worktree `base-192596f6`; the rig3 fixtures and frozen `round7-geometry.json`; the saved AniList corpus; `evidence/composition-language/{DESIGN,RULING-DESIGN}.md`.
- **Method and tools:** Extract the block contract first; write one falsifying test per risk (layer validator, effect compile, quiet-region anchor, cap role, parity); compose golden and build plans with the real rig; use focused pytest, ruff, pyrefly, import-linter, `npm run check`, and the heavy lock for every reel or run over 60 s.
- **Independent proof:** The base-generated golden plans; a base-vs-build contact sheet; the parity table with exact identity/order/reasons/src/factor/numeral/franchise and 4 px text boxes; the reel's per-day appearance reasons; the FRICTION/split-diff probe.
- **Rewritten ask:** Extract `block_language.py`; add the `layer` node, the four effects and the drop-cap type role; make r7 a block recipe and FormRecipe; delete `form_anime.py`, `form_geometry.py` and `form_render.py`; prove the ports against base-generated golden plans and the reel; gate this task with the focused commands and report what is not proved.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The one composer, reader and J5 judge consume the same closed plan. The owner and manager consume a reel where the Watching r7 look appears with a reason.
- **Plausible failure:** A block plan matches geometry but loses reason codes, order, franchise identity, numeral or picture factor; the legacy drawer still runs; a new look needs Python; a range-shaped episode label is baked into a Python format string.
- **Falsifier:** Golden comparison of real base and build plans for every rig3 frame, including reasons and identity; a focused test that refuses two masses in one layer and a non-enum anchor; a split-diff probe that adds a look with style rows only; the 10-day reel with a per-day appearance or exclusion reason.

## Plan
1. Create this task, pin the worktree, recall, read the base code and generate the golden once from `base-192596f6`.
2. Extract `contracts/block_language.py`; add the layer validator, closed effects, recipe fields, drop-cap role and compiler. Build pass: `flow/composition.py` (interpreter), `composition_types.py` (Scene), `composition_facts.py` (typed facts and words), `composition_text.py` (measured text), `composition_lead.py` (lead and bands), `composition_wall.py` (gallery sheets), `composition_checks.py` (furniture and accessibility). Each module owns one responsibility; the earlier 1,300-line interpreter was split before it grew further.
3. Write r7 as data, delete the three drawer modules, re-point the one-judge test, and prove golden parity on A4 and phone.
4. Run the focused static and test set, `npm run check`, the FRICTION/split-diff probe, and the reel under the heavy lock; make the review artefacts and ADR draft.
5. Self-review, gate with `--skip-verify`, commit named paths, and report FIRST-RENDER then EVIDENCE.

## Progress
- 2026-11-30: Task framed on `lane/bl1` at `7894e177`; recall recorded; manager note on range bindings incorporated.
- 2026-11-30: Golden generated once from `base-192596f6` (18 rig3 frames). A control at `7894e177` separates the refactor from accepted batch-1 reason additions. Golden parity 18/18 with declared engine-evolution exclusions; control parity 18/18 exact.
- 2026-11-30: Three drawer modules deleted (873 raw lines); eight composition modules added. Net curated Python +888, not the −330 ambition target: the typed interpreter and its seven narrow helpers cost more than the hand-drawn drawer. No ceiling was raised; `make check-sizes` is green.
- 2026-11-30: Owner's dynamic-values rule applied: sizes, offsets, cuts, tracking, crossing ratios, colour source and quiet threshold live in `tokens.json`/`blocks.json`/`words.json`; `LITERALS.md` classifies every remaining Python literal.

## Recall
### 2026-11-30T02:01:12+00:00 composition: RULE-006
### 2026-11-30T02:01:12+00:00 layout: none
### 2026-11-30T02:01:12+00:00 rendering: none
### 2026-11-30T02:01:12+00:00 frontend: RULE-010, RULE-009
### 2026-11-30T02:01:12+00:00 schema: none
### 2026-11-30T02:01:12+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
### 2026-11-30T02:01:12+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0088-amendment-24-the-block-language-has-a-layer.md` (gated draft; owner merges).
- `harness-local/agent-workflow/evidence/composition-language/bl1/`: `golden/` (18 base plans), `control/` (18 plans at `7894e177`), `build/` (18 composed plans), `PARITY-GOLDEN.json`, `PARITY-CONTROL.json`, `REEL-BASE-VS-BUILD.png`, `APPEARANCE.md`, `APPEARANCE-PRODUCT-PATH.json`, `LITERALS.md`, `SELF-REVIEW.md`, reel-base/, reel-build/, reel-one/.
- Full-size review: `harness-local/review/shots/block-language/bl1/REVIEW-FULLSIZE.html` plus every native PNG.
- Commits `53b42479` (block language + r7 port) and the EVIDENCE commit on `lane/bl1`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The r7 port reproduces the base engine's plans | `python parity.py golden/fixtures build/fixtures PARITY-GOLDEN.json --exclude-evolution` and `parity.py control/fixtures build/fixtures PARITY-CONTROL.json` | 18/18 with four declared engine-evolution exclusions; 18/18 exact against the integration control | Not byte equality with the frozen study; no owner visual verdict |
| The three hand-drawn modules are gone | `git diff --numstat 7894e177 -- 'backend/app/curated/**/*.py'` | 873 raw lines deleted; net curated Python +888, accepted as shared capability | BL-2/BL-3 zero-net-Python condition is future work |
| Focused consumers still pass | `.venv/bin/pytest -q -p no:randomly` on the 14 named curated test files | 189 passed, 1 pre-existing corpus failure (`test_a_video_lead_prints_on_the_cover_alone`, identical at `7894e177`) | No full gate; manager runs it in batch 3 |
| Static checks are green | `ruff check/format --check`, `pyrefly check`, `lint-imports`, `make check-sizes`, `gen_schema_doc --check` on all changed files | 0 errors; import-linter 13 kept; sizes 0 problems; schema doc up to date | No `make verify-fast/full` in a lane |
| The reader draws every layer as HTML text in order | `test_the_reading_order_is_the_draw_order`, `page-plan.test.ts` headingLevel rows, `test_text_on_art_refuses_without_a_declared_quiet_region` | 3/3 accessibility rules PASS | No screen-reader session; no WCAG audit of every stored edition |
| The full reel runs on 20 days with no route or pixel regression | `reel.py run --days $(cat reel-days.txt)` at `7894e177` and `lane/bl1` with `--previous reel-base --allow-missing-pictures` | rc 0 both; base 100.6 s, build 201.7 s; 40 reason_changed diffs, 1 pixel_changed (`live-2026-11-28` a4, 1,627 px = 0.011%) | 40 uncached image requests in each reel; no network warm |
| Watching r7 appearance is measured per day | `reel_report.py` + `appearance_probe.py` | reel 0/20 (`art.route=None`: harness builds editorial without `style=` at `review.py:599`); product path 2/20 (`watching-2026-11-28` and its grab, route `anime.grid`) | The reel cannot show the look until the harness seeds the style; no owner day verdict |
| The phone numeral fill is bounded | `npx vitest --run src/lib/curated/Primitive.render.test.ts` and `npm run check` | 1/1 test PASS; svelte-check 0 errors/0 warnings | No screenshot comparison of the clip in this pass |
| New values are style data | `LITERALS.md` + `LITERALS-COMPOSITION.txt` | cuts, floors, offsets, tracking, crossing ratios, fixed colour and quiet threshold all in `tokens.json`/`blocks.json`/`words.json`; remaining literals classified | Kiosk P3 probe not run in this lane |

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
- Reel input deficiency: `review._edited_day` (backend/app/curated/dev/review.py:599) builds the editorial plan without `style=`, so no route is seeded and the reel shows 0/20 appearances. The product path shows 2/20. Fix belongs to batch 3 with the real-days lane, not to BL-1's reader clip.
- Net curated Python is +888, not −330. Accepted by the FIRST-RENDER ruling only as shared capability; BL-2/BL-3 must add ≈0 net Python and keep a deletion ledger.
- Rebase onto `42ea7bbb` pending: batch 2 took schema 11 and added `score` fields; BL-1 takes schema 12 on top.

## Terminal Status
- **Current state:** EVIDENCE exit; FIRST-RENDER accepted by the manager (`RULING-FIRST-RENDER.md`). All four deliverables plus the approved reader clip are on `lane/bl1`.
- **Next action:** manager rebases `lane/bl1` onto `42ea7bbb` for batch 3 with real-days; fix the reel style seed and re-run the appearance table; then the full verification gate on the final revision.
- **PR:** none opened.
- **Merge commit:** none; gated ADR draft awaits owner merge.

## Verification

``` bash
make verify-fast
```
