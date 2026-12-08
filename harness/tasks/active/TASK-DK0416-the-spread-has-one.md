---
id: TASK-DK0416
title: "The spread has one entry point (the finer judge)"
owner: "Dhruv Khatod"
branch: ""
base: "e196e6d3"
status: IN_PROGRESS
subproject: "composition"
depends_on: []
created: "2026-11-18"
updated: "2026-11-18"
---

## Goal

The arrangement judge sees a spread's hierarchy: which piece the eye enters by, whether a
rival contests it, and how clear the entry is. The chosen arrangement gives every spread
one entry point. The parked equal-grid tie-break falls out of the same judge.

## Non-goals

The hero title's 24 px style defect (named, unmeasurable here — a style round owns it).
The pour's twin 306x204 stills on the lead page. The other lanes' files.

## Definition
- **Assumptions and readings:** The owner read the live pp5-6 spread as "my eyes are
  darting everywhere with no clear idea what I should see first." The parked seam note said
  the equal-grid tie-break needs a judge that sees what book._cost cannot. Four measured
  dead ends already existed (evidence/dk0406/handoff.md); this lane read them first.
- **Questions asked:** None needed — the direction was the owner's and Luna's; the method
  was the parked seam's.
- **Beyond the ask:** The judge states three numbers (pass share, entered share, clarity)
  and the templates open on one mass and its cast, never two same-scale masses.
- **Raw material:** critic/rhythm.py (the piece model, extracted to critic/piece.py);
  flow/arrange.py (the rank); flow/templates.py (the openings); the corpus numbers to hold
  (heavy 0.571/16pp, underfill, consecutive variety 0.698).
- **Method and tools:** Red-first on the live day's fifth spread; before/after numbers on a
  clean worktree with only this lane's files; the four prior dead ends as the negative
  space.
- **Independent proof:** The red-first test; the corpus numbers held; the fresh Luna's
  taste pass on the re-shot spread.
- **Rewritten ask:** Make restless spreads impossible for the judge to choose, not merely
  rare.

## Budget

The round's hard lane. Proportionate to the mechanism it lands.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Every spread the engine composes has one unambiguous entry.
- **Plausible failure:** The judge trades rhythm for clarity, or the numbers regress
  corpus-wide.
- **Falsifier:** contested 37 -> 23 across 13 days with heavy held and live moved 0.375 ->
  0.429; underfill 37 -> 41 equals the brief's own bar (+4 air, stated).

## Plan
1. The judge's sight: Spread.entry/contested; score states three numbers.
2. The templates: still_hero opens (HERO, tile+brief); grid_of_stills opens (cell, brief).
3. Red-first; before/after; the dead ends recorded.

## Progress
- 2026-11-18: Lane complete (no commit). critic/piece.py extracted (a faithful move, the
  reviewer verified function-by-function); rhythm.py back in budget (837 -> ~690). Numbers
  on a clean worktree, 13 days: passing 32->34, contested 37->23, live-refetched 0.375 ->
  0.429/16pp, live-desks 0.250 -> 0.500, heavy held, consecutive variety 0.698 held; one
  pinned pair 0.430 -> 0.429 re-pinned. FOUR MORE measured dead ends recorded (hard codes;
  entry-first ranking; still_hero without a second band; grid_of_stills alone) — see
  evidence/dk0416/handoff.md. Reviewer defect 3 in fix: HIERARCHY_CODES' entry/competition
  codes were never emitted; smell 10: the dead still_hero_rows deleted (reviewer).
  Named for the next rounds: the hero title's 24 px under a 30 px module (style round);
  the pour's twin stills.

- 2026-11-19 (r9): The judge gains the cast-of-equals penalty (owner's ruling, capture
  d4f1fc4c): piece.equals(), Spread.cast, rhythm.equal_cast as a limit reason with the
  measured params, score's last key. Red-first: 5 of 6 fail at HEAD. Corpus byte-identical
  (33/52/25, heavy 0.571, live 0.429, variety held); 13 of 84 spreads named as casts, 4 of
  them pass every check today. FOUND DEAD END (recorded in evidence/dk0416/cast-handoff.md):
  the penalty is INERT on today's pour — the equal cells are flow/desks.py rows, and the one
  lower-cast candidate loses a passing spread and 9900 px. The p5/p9 hop is the pour's own
  shape, not an arrangement choice; live(5,6) is not a cast (its defect is the named twin
  stills). The pour needs a crowned option before the penalty can bite — fork sent to the
  owner. critic/fill.py extracted (rhythm.py 761 -> 663, under budget).
- 2026-11-19 (r9 review, Luna's pass): the p7 'empty outlined image box' on the crowned
  fullstory day is the dead-remote class — the Verge URL 404s at source, the deferred
  image-caching seam DK0415 already owns (p15 Getty's class) — NOT a composition defect;
  the plan correctly draws what the facts state.

## Recall

## Artifacts
- evidence/dk0416/handoff.md (the four dead ends); harness-local/review/shots/r8/

## Claims
- | claim | probe | result |
  |---|---|---|
  | The live day's fifth spread gives the reader one entry | the red-first test (contested -> not contested) | passed |
  | The corpus numbers held | 13-day before/after in a clean worktree | held (heavy 0.571, variety 0.698; live improved) |
  | The entry/clarity numbers reach the plan record | the reviewer's defect 3 | in fix (the codes were never emitted) |
  | The spread reads as one entry on pixels | Luna's taste pass on r8 | not proved (pending) |
