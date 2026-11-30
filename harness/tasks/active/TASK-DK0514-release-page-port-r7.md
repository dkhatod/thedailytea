---
id: TASK-DK0514
title: "Release page port: r7 on real mornings"
owner: "Dhruv Khatod"
branch: ""
base: "dd396ede44f70476e3c217c44c9f2420907f7e13"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Print the Watching release page as a poster on real mornings: the lead show's own cover owns the page, its display title and typed episode print on the quiet side, its numeral is cut from its own art, and every other aired show prints once as a diagonal band. Prove it at base dd396ede with 100% A4 and phone crops beside the v2 sketches and r7 on the four named days, and state DEFERRED for a marquee unless an honest six-aired-show day exists.

## Non-goals

Cover, Reading, More, B-FIELD/B-BLEED, shared tokens outside Watching, desk routing changes, new plugins, a fabricated six-show scenario, and the full verify gate (the manager runs it).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Poster" means `poster.plate` as a BL-1 style layer whose bound picture is the lead's own cover; "meta" means a typed `Entry.batch` / aired instant, never a prose string. The v2 sketches are the design target; r7 is the floor. I read "same state" as the sketch whose show count and band state match the real day.
- **Questions asked:** KICKOFF asks two blockers with recommendations: (1) watch-28's programme lead has no cover in the facts while a same-series ranking item states one — inherit that typed cover, or use a colour field for that day? Recommend inheritance from the same `series_id`. (2) the reel has no measured picture capacity and no cached cover for 195604 — warm the real AniList large covers once with a stated per-run ceiling, or print a smaller honest cover? Recommend warming the real URLs, never a stand-in asset. No answer yet.
- **Beyond the ask:** Bind one band's episode, art and kicker to the same typed entry so a wrong association fails a test, and make the no-poster state an honest designed fallback instead of a blank half page.
- **Raw material:** `BRIEF-PORT.md`, `HANDOVER.md`, rulings, THE-PAINTING §Watching and §VISUAL SELF-REVIEW, ADR-0088 amendments 24/25, the four real/scenario day files in `harness-local/agent-workflow/evidence/merge-batch-3/reel-corpus/`, the final-a4 plans/PNGs, the v2 sketches and the r7 shot.
- **Method and tools:** Trace route → form → layers → plan with a pinned product probe; test the consuming plan and rendered pixel, not a helper; render under memguard and the heavy lock; hostile 100% review of every frame; `check_sizes.py` and focused tests only.
- **Independent proof:** 100% crops of the plan's printed title/poster/numeral/bands on each named day; loop checks for title presence, numeral/band agreement, overlap, contrast and no future episode; red test for numeral/art association; r7 and the v2 sketch beside the same state.
- **Rewritten ask:** Take the Watching block rows from the accepted design, bind them to real aired facts, and prove on four real/scenario days at A4 and phone that a reader sees an art-led poster page with no duplicate show, no wrong episode and no fake marquee.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The reader of the A4 and phone Watching pages; the reel and nightly export consume the same `load_style()` call and page plan.
- **Plausible failure:** A plan records a poster but the page prints an empty navy half; a numeral shows one show's episode while its band states another; a future episode enters; a cover is upscaled past its pixels; a show prints twice; the marquee invents shows.
- **Falsifier:** Product probe of route → form → layers → plan on watch-28; the loop's pixel and plan checks on all four days; a red test where numeral text, art source and band disagree; positive-control crop of the lead's real title and art.

## Plan
1. KICKOFF: trace why no poster primitive prints and exit with two data/asset questions.
2. CHECKPOINT: after the ruling, port the typed rows and show the hero on watch-28 at 100% beside banner-v2.
3. EVIDENCE: all named days, A4 + phone, six axes with pixel facts, marquee decision, self-review and focused checks.

## Progress
- 2026-11-30: New task opened at dd396ede; KICKOFF probe traced `anime.grid → anime.poster → watch.p1 → poster.plate → composition_lead.poster`; watch-28's lead programme entry has `picture=None` and reel facts have no measured capacity, so `poster()` returns no primitive.
- 2026-11-30: KICKOFF approved; cover inheritance, extra-large measurement and bleed rows landed. Five red tests then went green; two self-review renders moved the phone title below the numeral.
- 2026-11-30: Final loop under the heavy lock: 5 days × 2 frames, 101 checks, 0 failures; EVIDENCE exit and native gallery written.

## Recall
### 2026-11-30T10:07:19+00:00 composition: RULE-006
### 2026-11-30T10:07:19+00:00 layout: none
### 2026-11-30T10:07:19+00:00 rendering: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/evidence/release-page/PORT-EXIT-KICKOFF.md`, `PORT-EXIT-CHECKPOINT.md`, `PORT-EXIT-EVIDENCE.md`, `SELF-REVIEW.md`, `PORT-HANDOVER.md` (main checkout, untracked).
- `frames/*.png`, `checkpoint/recompose-*.png`, `REVIEW-FULLSIZE-PORT.html`, `loop-final-recompose/index.html` and `loop-state.json`; exits `PORT-EXIT-RECOMPOSE-CHECKPOINT.md` and `PORT-EXIT-RECOMPOSE-EVIDENCE.md`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A real watch-28 morning prints Black Clover's own large cover at its native size, bleeding top and left. | `compose_one('watching-2026-11-28-watching-grab', …)` then `plan.pages[0].primitives[1]`; 100% crop in `checkpoint/checkpoint-watch28-hero-beside-banner-v2.png` | box `(0,0,460,651)`, src `…/cover/large/bx195604-…jpg`, `form.effects=['bleed']`, `plane='art'` | The owner has not judged the picture; only the plan and my 100% review. |
| The cover inheritance is typed and explains itself. | `entries_for()` probe on the measured reel input; `backend/tests/test_curated_release_page.py::test_a_series_cover_reaches_the_band_whose_episode_states_none` | reason `picture.inherited{from: series, series_id: anilist:195604}`; 27 focused tests pass | One synthetic band plus one real day; other sources with the same shape are untested. |
| The nightly ingest measures the same extra-large cover URL the hero prints. | `test_the_ingest_picture_desk_measures_the_extra_large_cover`; call site `backend/app/services/ingest_store.py:92-96` → `measure_changed` → `record_quality` (`picture_sizes.py:257`) | 1 decode, `capacity.px_w=460`, `px_h=652` from real cached bytes; 90 focused backend tests pass | No scheduled 05:30 launchd execution was run; proof is the narrowed code path and its test. |
| The loop's release checks pass on the plan the reader draws. | `scripts/edition_reel/loop.py --once … --out …/loop-final-recompose`; `loop-final-recompose/loop-state.json` | 89 checks, 0 FAIL, 0 errors; 27 loop/release-check tests pass | Checks are plan-level plus manifest; the 100% pixel proof is the accompanying crops. |
| Two aired shows fire a diptych from style data, not a Python branch. | `forms.json` rung `min=2,max=2` → `watch.diptych`; `blocks.json` slots left/right; `test_the_two_show_rung_names_a_diptych_block` | two native 397 px covers on watch-28 A4; 76 backend tests pass | No diptych sketch exists; judged against the r7 panel and the owner's direction. |
| Non-aired AniList cards cannot take the cover lead. | `test_the_day29_anilist_card_does_not_take_the_cover_lead` on the pinned day-30 corpus | lead is not the Aoashi synopsis card; typed reason `eligibility.not_aired` | Only day-29's pinned capture was checked. |
| No honest six-aired-show scenario exists in the named data, so the marquee is DEFERRED. | `entries_for()` probe on `scenario-watch-wall-13` and `scenario-binge-12` | wall-13 = 4 aired rows / 2 franchises; binge-12 = 0 aired programme rows | Other unlisted real days were not swept. |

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
- None. Two named open problems (A4 two-show empty field and dark numeral fill) need an owner taste ruling; neither blocks the evidence.

## Terminal Status
- **Current state:** recompose CHECKPOINT/EVIDENCE written after the owner's count direction; four real/scenario days × 2 frames at native size; WIP recompose diff in the owned worktree.
- **Next action:** Manager/owner review of `REVIEW-FULLSIZE-PORT.html` and the native diptych comparisons.
- **PR:** none
- **Merge commit:** none

## Verification

Lane rule: no `verify-fast`/`verify-full` in a lane. Exact focused commands on the final revision:

``` bash
# worktree /Users/dkat/Documents/cs/thedailytea-wt/release-page
memguard.sh 3000 420 env PYTHONPATH=backend uv run pytest -q \
  backend/tests/test_curated_release_page.py backend/tests/test_curated_anime_look.py \
  backend/tests/test_curated_release_facts.py backend/tests/test_curated_anilist_facts.py \
  backend/tests/test_picture_sizes.py backend/tests/test_anilist_art_fields.py
# => 76 passed, 4 warnings, wall 7.69 s, peak 303 MB (final recompose revision)
memguard.sh 2000 180 env PYTHONPATH=scripts/edition_reel uv run pytest -q \
  scripts/edition_reel/tests/test_release_checks.py scripts/edition_reel/tests/test_loop.py
# => 27 passed, wall 0.15 s, peak 28 MB
uv run ruff check <14 changed files>; uv run ruff format --check <same>; uv run pyrefly check <product files>; uv run lint-imports; python3 scripts/check_sizes.py
# => all clean; check_sizes: 9 known over-ceiling files, 0 new problems
memguard.sh 3000 540 uv run python scripts/edition_reel/loop.py --once --days watch-28,day-30,quiet-10,wall-13 --frames a4,phone --out .../loop-final-recompose --port 4343
# => rc 0, 89 checks, 0 FAIL, 0 errors, compose 64.3 s (concurrent), peak 486 MB
```

Three IDs in `test_curated_composition_language.py` fail identically at clean base `dd396ede`; proved in a temporary clean worktree and not touched by this lane.
