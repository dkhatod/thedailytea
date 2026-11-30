---
id: TASK-DK0511
title: "2a Watching release page: the lights go down"
owner: "Dhruv Khatod"
branch: ""
base: "03339786edcc965f32c6bb0a766903f257d0ab6e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Print the Watching release page as a poster: each aired show owns a band of its own art and its typed batch range; one bright binge window; no orphan labels, muddy fields or legacy green. Prove the page at base 03339786 on at least three real days, one six-show day, A4 and phone, beside study r7.

## Non-goals

Cover, More, Reading, B-FIELD/B-BLEED peaks, house tokens outside Watching keys, desk routing in `editor/`, frontend CSS.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Release page" means the `anime.grid` route and its `watch.p1` / `watch.follower` / `watch.wall` blocks. "Marquee wall" means a new rung in `forms.json`, not a code branch. "Band material" means `entry.banner` with a designed fallback from `entry.picture`, `entry.colour` and type. I chose these because the style files own the route and blocks at this base.
- **Questions asked:** (1) Who owns AniList items under News? Ruling: this lane, narrow desk decision, data first. (2) May I replace `_meta`/`_kicker`? Ruling: yes, net Python ≤ 0. (3) Who owns shared smear/slab/footer? Ruling: house-frame lane; I use Watching keys and keep the crisp scrim. New DESIGN questions A (ADR), B (band height needs geometry), C (wall data has no episodes) await a ruling.
- **Beyond the ask:** Make the batch a typed fact with one band per aired franchise, so a new source needs data only. Show the range with its window and reason, not a decorative label.
- **Raw material:** `harness-local/corpus/grab/`, `corpus/nightly/`, `corpus/scenarios/`, `corpus/anilist/`; the base's reel bundles at `harness-local/agent-workflow/evidence/merge-batch-3/reel-final-step2/`; THE-PAINTING §Watching; RULING-FIRST-RENDER faults 1–7; study r7 PNGs.
- **Method and tools:** Cheap route preflight first, then the reel; `route_probe.py`; 100% pixel review against r7; a hostile proofreader pass on every frame; `check_sizes.py` and focused tests only.
- **Independent proof:** Reel route table with reason codes; per-frame PNG crops at 100%; the base bundle beside the lane bundle on the same oracle; ruff and focused tests.
- **Rewritten ask:** Own the Watching style rows and remove dead Python defaults. Prove on real days that aired shows print as art-built bands with typed ranges, that no band is empty, and that the result beats r7 on the named faults. Ask before touching desk routing, frontend CSS or shared tokens.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The reader sees the Watching A4 and phone pages; the reel and the nightly export consume the same `load_style()` call.
- **Plausible failure:** A route fires but the drawer draws News articles; a range prints from raw episode numerals; a no-banner show leaves an empty band; a six-episode single show gets a false binge label.
- **Falsifier:** Per-day desk census and route table; positive-control crops of the target range and numeral; a no-banner and a single-show frame; the same reel on base and lane.

## Plan
1. KICKOFF: done (facts with counts, banner/desk census, exists/tried/gap).
2. DESIGN: done (style rows per band state, 100% sketches, falsifiers, rival, sizes, doc triggers, decisions A/B/C).
3. Build only the approved rows and literal deletions after the rulings and rebase; render, self-review, focused checks; EVIDENCE exit.

## Progress
- 2026-11-30: Worktree created at 03339786; task opened; two nightly days composed at base (day-28 news.front 11 A4 pages; day-29 anime.grid 1 A4 page). KICKOFF written.
- 2026-11-30: KICKOFF approved with three rulings. DESIGN packet and 4 native-size band sketches written; path:line verifier `checks=36 failures=0`; no product file edited.
- 2026-11-30: DESIGN engine plan approved, art rejected. RULING-DESIGN read in full; 8-point redesign written in DESIGN-2.md with 4 native sketches, 8 disproving crops and a 20-row episode-day census (0 real days with >=6 aired shows). Verifier `checks=49 failures=0`. Awaiting question D, am.25 addendum acknowledgement and house-frame sha.

## Recall
### 2026-11-30T05:49:31+00:00 composition: RULE-006
### 2026-11-30T05:49:31+00:00 layout: none
### 2026-11-30T05:49:31+00:00 rendering: none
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
