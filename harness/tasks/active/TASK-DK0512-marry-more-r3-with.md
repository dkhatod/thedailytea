---
id: TASK-DK0512
title: "Marry More r3 with mixed.html's back page"
owner: "Dhruv Khatod"
branch: ""
base: "4df1a05bf916001f7ac61b94f5b9a4640c282215"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

More is the last cup: a compact, exact, calm map of what is left, marrying r3's
section → source grouping, one monument minute figure and sized Watching rows with
mixed.html's plain paper, dense two-column numbered rundown that fills to the foot.
Done means real nightly and grab days render on A4 and phone with no clipped or
duplicate row, no invented length, no dev word, no empty picture box, a quiet
Coming-up strip and one honest colophon, all driven by style data.

## Non-goals

Cover, contents, Watching pages, Reading pour, cut truth, preview-grid mechanism,
and fixing Watching-page desk details that only appear outside More.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "marriage" means one More grammar on the engine's
  measured plan, not a static copy of either study. Style-visible values go in
  magazine style JSON; the collector's ledger stays the authority for minutes.
- **Questions asked:** KICKOFF questions are pending (base sha mismatch; the
  empty-box shot is an `exhibit` page, not `section="more"`; the monument and
  Coming-up boundaries). Reversible choices are mine until ruled.
- **Beyond the ask:** Make each More row carry its structured reason where the
  reader can see why it is here, without printing a dev word; one colophon line
  that tells the truth about the edition.
- **Raw material:** THE-PAINTING §More, SECOND-LOOK axes, r3 and mixed.html PNGs,
  the two pinned nightly captures, `flow/furniture/more.py`, `more_entries.py`,
  `desks.py`, `source_lines.py`, `furniture/end.py`, `contracts/minutes.py`.
- **Method and tools:** Read callers first, red falsifier first, reel route table
  before looks, cheap two-day compose preflight, memguard on probes, 100% pixel
  self-review with r3 and mixed.html beside each frame.
- **Independent proof:** Rendered A4 and phone PNGs on ≥ 5 days, scored 1–5 on
  six axes with pixel facts; focused tests on touched modules; check_sizes;
  comparisons with the two references; `git diff` literal census.
- **Rewritten ask:** Build the least mechanism that makes More a curated last
  cup on the product's own plan, prove it on real days at 100%, expose every
  new visual value as style data, and report what is not proved.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The reader of the last page, on A4 and phone, sees
  every leftover once, grouped, honest and complete.
- **Plausible failure:** A grouped count or one monument figure disagrees with
  the ledger; a missing length becomes "1 min"; a missing picture leaves a box;
  a title clips; two sources print the same row twice.
- **Falsifier:** A plan/render check on real days asserts the printed rows equal
  the plan's More ids exactly, each length is ledger-backed, no box without a
  picture, and no title over two lines; a valid thin day must pass unchanged.

## Plan
1.
2.
3.

## Progress
- 2026-11-30: rebased open diff onto 4df1a05b (house palette + loop). Earlier: rebased open diff from 03339786 onto lane/integration fec6d9e1 with a saved patch; words.json conflict resolved by taking the new base and reapplying More labels.

## Recall
### 2026-11-30T05:59:24+00:00 composition: RULE-006
### 2026-11-30T05:59:24+00:00 layout: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Evidence: `harness-local/agent-workflow/evidence/more-marriage/` (main-checkout path): `EXIT-KICKOFF.md`, `DESIGN.md`, `EXIT-DESIGN.md`, `EXIT-EVIDENCE.md`, `SELF-REVIEW.md`, `reference/REVIEW-FULLSIZE.html`.
- Product diff: `flow/furniture/{more,end}.py`, `flow/{more_entries,source_lines}.py`, `styles/magazine/{blocks,tokens,words}.json`, `backend/tests/test_curated_more_marriage.py` plus two existing test files.
- ADR-0088 amendment 28 (new reason codes) is manager-owned; no `docs/` file edited in this lane. Shared helper: db61e52c; landing commit sha recorded in evidence/LANDING.md. No PR.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| More prints one honest monument and counts from printed lines | `reference/loop-crops/loop-day-2026-11-28-a4-p9.png`; `test_desk_head_counts_numbered_rows_not_group_notes` | `260 MIN`; News 16 over 16 numbered rows; 29 items | Days with only grouped notes |
| No empty box, badge or play mark on More art | `test_no_picture_box_prints_without_a_picture_file`; `test_more_picture_carries_no_video_length_badge` | 0 empty boxes on 5 proof days; 6 pictures with `badge=None`, `play=False` | A future refused picture pixel |
| Thin day is one designed page | `test_thin_more_is_one_page_with_a_typographic_index_to_the_foot`; `loop-nopictures-...-a4-p4.png` | 1 A4 page; note + colophon; ≥75% text area | Goodbye field below colophon |
| Focused tests and static checks pass | `reference/focused-landing-final.log`, `reference/green-typesetting-all.log`, `reference/loop-landing.log` | 119 passed, 2 deselected; 23 new tests pass; ruff clean; pyrefly 0 errors; check_sizes 0 problems; net 259 product Python | Not the whole fast/full gate; two corpus-heavy tests hang at base |
| Final ruling fixes | `reference/loop-crops/loop-day-2026-11-28-a4-p10.png`, `loop-day-2026-11-29-a4-p9.png`, `loop-day-2026-11-29-a4-p10.png`, `loop-nopictures-2026-11-13-a4-p4.png`, `reference/focused-final-ruling.log` | proximity law and 85% fill checks pass; 121 focused tests pass | No owner visual ruling yet |
| Two landing fixes | `reference/loop-crops/loop-day-2026-11-29-a4-p9.png`, `loop-day-2026-11-28-a4-p10.png`, `reference/green-typesetting-all.log` | no widowed head; fixed row rhythm; 23 new tests pass | No owner visual ruling yet |
| Seven EVIDENCE-2 fixes | `reference/EXIT-EVIDENCE-2.md`, `reference/REVIEW-FULLSIZE.html`, `reference/green-round2-all-2.log` | numeral sentence, no stub, one title size, 8% p10 text gap, schedule-aware goodbye, no duplicates, reason note; 21 tests pass | No owner visual ruling; 7-day loop still in backlog |
| Coming-up strip is ready but not pixel-proved on real data | `test_coming_up_prints_only_with_real_items_and_once_at_mores_foot`; `all-days.log` | one fixture row with date; every pinned day has `coming_up=[]` | No real day binds `coming_up` |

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
- No pinned real day binds `coming_up`; final pixel proof of the Coming-up strip is not possible on this corpus.
- Two corpus-heavy tests time out at `4df1a05b` in a clean worktree; deselected by name in the lane.
- `loop.py` with 7 mixed days fails a grid-reuse assertion; 4-day loop and focused shoot pass.

## Terminal Status
- **Current state:** final ruling fixes committed; helper db61e52c landed; status READY_FOR_REVIEW.
- **Next action:** manager includes this lane in batch 4 and runs the canonical gate.
- **PR:** none
- **Merge commit:** none

## Verification

Gate: `uv run harness/bin/harness.py task update TASK-DK0512 --status READY_FOR_REVIEW --skip-verify`
-> rc 0, status READY_FOR_REVIEW. Focused commands run on the final revision:

``` bash
memguard.sh 2000 180 uv run pytest -q -p no:randomly backend/tests/test_curated_facts_source_display_name.py backend/tests/test_curated_more_marriage.py backend/tests/test_curated_more.py backend/tests/test_curated_furniture.py backend/tests/test_curated_ledger_source_lines.py -k 'not immutable and not front_counts'
# 119 passed, 2 deselected in 23.18 s, rc 0 (reference/focused-landing-final.log)

memguard.sh 1000 120 uv run pytest -q -p no:randomly backend/tests/test_curated_more_marriage.py
# 23 passed in 0.10 s, rc 0 (reference/green-typesetting-all.log)

uv run ruff check --output-format concise <10 changed .py files>   # all checks passed
uv run ruff format --check <10 changed .py files>                  # all formatted
memguard.sh 2000 240 uv run pyrefly check <4 changed curated modules>  # 0 errors, 1 warning
python3 scripts/check_sizes.py                                     # 0 problems

memguard.sh 2000 420 uv run python scripts/edition_reel/loop.py --days day-2026-11-28,day-2026-11-29,nopictures-2026-11-13,scenario-no-art --frames a4,phone --once
# 4 days, rc 0, 35.1 s, peak 810 MB (reference/loop-last-fix.log)

Final ruling commands:

``` bash
memguard.sh 2000 180 uv run pytest -q -p no:randomly backend/tests/test_curated_facts_source_display_name.py backend/tests/test_curated_more_marriage.py backend/tests/test_curated_more.py backend/tests/test_curated_furniture.py backend/tests/test_curated_ledger_source_lines.py -k 'not immutable and not front_counts'
# 121 passed, 2 deselected in 21.92 s, rc 0 (reference/focused-final-ruling.log)

memguard.sh 1000 120 uv run pytest -q -p no:randomly backend/tests/test_curated_more_marriage.py
# 25 passed in 0.13 s, rc 0 (reference/green-final-round.log)
```
```

No `make verify-fast`/`verify-full` in the lane; manager runs the canonical gate.
