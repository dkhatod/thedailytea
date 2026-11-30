---
id: TASK-DK0497
title: "Proper news: Sunday feature opener beyond News r4"
owner: "Dhruv Khatod"
branch: ""
base: "8261d4f0e0f18e814974b7972ad5d256f9605073"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "edition-1"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Print a proper Reading section on real days: every picture belongs to its story's block, news videos from news outlets print in News as still + play mark + minutes, and each News spread has one earned bold moment with no dead area. Prove it on five real days at A4 and phone against News r4 and base fec6d9e1.

## Non-goals

Tokens/looks (house-frame lane), Watching release page, More, cover, anime desk rows other than news-outlet video, general sections-as-records (wave 2).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "News" means the Reading pour (News, Local, Long reads), not the cover or More. A picture is bound to a story when its own headline is in the same printed block. Cut endings stay ordered curatorial options; this lane does not pick them globally.
- **Questions asked:** KICKOFF asks about the material fork between removing suite plates and rebinding pictures to headlines; owner steer 2026-11-30 says own decisions inside the brief, so default to the reversible style-led binding unless the manager rules otherwise.
- **Beyond the ask:** a news-page detector that fails any orphan picture on every real day, beside base, so the fault cannot return.
- **Raw material:** corpus/real days, reel-final-tip day-29 A4 PNG/JSON, news-art/round4 PNGs, THE-PAINTING §Reading, product code that emits the suite plate.
- **Method and tools:** read callers first, red test on the real day, change style data before Python, compose under memguard, view every frame at 100%, hostile proofreader.
- **Independent proof:** automatic orphan check plus rendered 100% crops and a reader pass on five days; scores tied to pixel facts; base comparison on the same oracle.
- **Rewritten ask:** make the Reading pour print stories with their own pictures and headlines, one earned bold moment a spread, clean cuts and previews; prove it against the floor on real days.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** the reader of the A4/phone pages; a picture must appear with its story's headline, and News must carry news videos.
- **Plausible failure:** a suite plate still prints pictures with only `[1] [2] [3]` captions; a news video keeps the Watching desk; a fix works on day-29 but not on the busy/no-picture days.
- **Falsifier:** group/headline check on printed primitives for all five days, with a known bad day failing at base and a valid story plate passing after the change.

## Plan
1. KICKOFF facts: route table, emitter callers, floor review.
2. DESIGN packet + failing falsifiers on real data.
3. Build style-led fix, self-review, focused tests, EVIDENCE.

## Progress
- 2026-11-30: worktree at fec6d9e1 and task opened; floor viewed at 100%; KICKOFF exit written and approved.
- 2026-11-30: DESIGN packet, base orphan probe and page-type pairing written; approved with hierarchy change.
- 2026-11-30: EVIDENCE written; polish ruling landed six items; rebased onto integration `db61e52c` and wrote EVIDENCE-2 with 100% before/after crops.

## Recall
### 2026-11-30T07:20:32+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-30T07:20:38+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Branch `lane/proper-news` final commit **`bdd5832b`** on integration `75e12581`; `EXIT-FINAL.md`, `EXIT-FOLLOWUP-EVIDENCE.md` and `EXIT-FIX-EVIDENCE.md` record the landed work, the real morning and the fix round.
- `harness-local/agent-workflow/evidence/proper-news/EXIT-KICKOFF.md`, `DESIGN.md`, `EXIT-DESIGN.md`, `EXIT-CHECKPOINT.md`, `EXIT-EVIDENCE.md`, `EXIT-EVIDENCE-2.md`, `SELF-REVIEW.md`, `REVIEW-FULLSIZE.html`, `final/` and `round2/` crops.
- No PR yet; no ADR (manager ruling: no contract shape change).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Every desk picture carries its own headline on five real days | `loop-all/loop-state.json` -> checks; saved `ORPHAN-BASE.json` | base 9/6/3 orphan groups; final 0 findings across 10 frames; 61 checks, 0 FAIL | Blank cached pixels are not a group defect |
| News videos route to News through the stated-desk seam | `scripts/set_news_video_desks.py` and `scripts/compose_with_stated_desks.py` | 2 rows written, `desk.stated` in plan and colophon, 100% play-mark crops | Loop's dev station passes `source_desks={}`; product-path compose used for proof |
| Suite row has a real hierarchy, not three equal cells | `backend/tests/test_curated_exhibit.py` | lead picture 364 px vs 129 px subs; title 52 px vs 20 px; 42 focused tests pass | Lead is widest-picture story, not editor choice |
| Production checks on touched files pass | `ruff`, `pyrefly`, `check_sizes.py`, `lint-imports` commands in EXIT-EVIDENCE | ruff clean; pyrefly 0 errors; check-sizes 0 problems; 13 import contracts kept | Lane did not run verify-fast/full |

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
- Open: `dead_area` FAIL on 12 rows after the fix round; see EXIT-FIX-EVIDENCE.md. Previously open quality misses are in EXIT-EVIDENCE: nopictures A4/phone and heavy A4 p4 exceed 25% dead area; day-28 blank cached sub frame; pre-existing empty fullstory p5.

## Terminal Status
- **Current state:** READY_FOR_REVIEW after EVIDENCE-2 and the final ruling; branch committed at `0f22aa2a`, worktree clean.
- **Next action:** manager/reviewer checks the native-size gallery and rules on the three dead-area misses.
- **PR:** none opened by this lane.
- **Merge commit:** none.

## Verification

Lane gate is `--skip-verify` by owner smart-testing rule; exact focused commands and results are in EXIT-EVIDENCE.md and EXIT-EVIDENCE-2.md.
First evidence: 42 focused tests in 0.45 s; five-day loop 61 checks / 0 FAIL.
Polish final: 88 focused tests in 0.84 s; five-day loop 71 checks / 0 FAIL. Follow-up final at `bbd89e98`: 92 focused tests in 0.95 s; ruff clean; pyrefly 0 errors; check-sizes 0 problems; lint-imports 13 kept; five-day loop 5 days, 81 checks / 0 FAIL, 91.7 s, peak 788 MB, 0 shoot failures. One earlier desk_flow suite hit its memguard ceiling (240 s, 1,984 MB) and is recorded as a finding, not retried.
