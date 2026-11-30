---
id: TASK-DK0494
title: "Give each editor's cut a judged ending on the page"
owner: "Dhruv Khatod"
branch: "lane/cut-truth-build"
base: "42ea7bbbf6bd94adf040e077547d0ab9e8033718"        # lane/integration tip; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Every printed reading article ends at an editor-judged good ending that fits its measured page, has at least three paragraphs and about 250 words, and prints in at most two pages for the lead or one for any other article. The plan states the chosen ending and its rank as structured reasons; early ends are followed by one uniform style-declared preview grid. Done means the 28 and 29 November real nights and the ten labelled articles pass these checks, with before/after page frames at native size.

## Non-goals

No change to owner labels, no second cut authority in flow, no new primitive type or Svelte edit, no stored-edition schema bump, no new reader setting, no verify-fast or verify-full in this lane, and no gate claim before the held-out sheet is labelled.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Good ending = owner `could` union `best` union the true end. The page decides among ordered good endings by measured fit, not by a word estimate. Owner labels are an outside judge and stay unedited. A continuation is a page break inside one article's body.
- **Questions asked:** KICKOFF asked three contract questions. The manager ruled Q1(a) reuse `flow/row.py` with style blocks; Q2(a) with the ordered-list condition; Q3(a) a blank held-out sheet from nightly mornings. A DESIGN delta now asks how the composer carries the ordered list: recommended one optional `BodyCut.endings` field, because the base has no typed home for it.
- **Beyond the ask:** Make a department or look arrive as style rows. Rework the weak role-literal and one-cut seams now rather than patching a later department. Name every deletion the landing retires from the retirement ledger.
- **Raw material:** `harness-local/agent-workflow/evidence/cut-truth/{DESIGN,RULING-DESIGN,BRIEF-BUILD,KICKOFF-BUILD,RULING-KICKOFF-BUILD,DESIGN-DELTA-BUILD}.md`; `cut-windows/OWNER-LABELS.json` and `LABEL-SHEET.html`; pinned corpus `real/live-2026-11-28-repaired.json`, `nightly/day-2026-11-28.json`, `nightly/day-2026-11-29.json`; product code at 42ea7bbb.
- **Method and tools:** Red consumer tests first on real articles, then minimal product edits, then focused tests on touched modules and direct callers, ruff/pyrefly/import-linter on changed files, `scripts/check_sizes.py`, and a two-seed byte guard. A reel diff explains every changed row.
- **Independent proof:** Owner cut windows on ten labelled articles (engine end in marks union end), before/after pages at 100% for the nightly morning, a deliberately bad end that fails the guard, and a held-out sheet the owner labels later. Neither the builder nor a passing test substitutes for these.
- **Rewritten ask:** Build the page-chosen editor's cut with a floor, at most one continuation, a later-ending preference, and one uniform preview grid after an early end; prove it on real nights and record what remains unproved.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A reader of a generated issue sees a substantial, complete-feeling article and a clean preview grid when the page ends the story early.
- **Plausible failure:** The editor's word estimate decides instead of the measured page; a cut lands off the owner's good endings; a stubby or two-continuation article prints; two cut authorities disagree; a preview grid leaves a gap.
- **Falsifier:** Force a short page and assert the composer takes the first fitting ordered ending; mutate the plan to a bad end and assert `critic/rules/cuts.py` fails; assert one cut authority and one uniform grid in a rendered frame.

## Plan
1. Resolve the DESIGN delta contract question before product edits.
2. Write red consumer tests on real articles: ordered endings, measured fit, floor, continuation cap, one cut authority, preview grid.
3. Implement the approved cut path and style values; delete the listed rows; add the held-out sheet and before/after frames.
4. Run focused checks, a two-seed byte guard and the reel diff; record claims, limits and cleanup.

## Progress
- 2026-11-30: KICKOFF, delta question and rulings recorded; harness task created; DESIGN §2.5/F2 deviation recorded in `DESIGN-DELTA-BUILD.md`.
- 2026-11-30: F1-F5 written red on the tracked real extract, then the cut path, preview grid, critic guard and style values implemented. New ADR-0088 amendment 26 drafted; accepted amendment 13 untouched.
- 2026-11-30: focus tests green (74 passed), static checks green except one pre-existing pyrefly error proved at base; reel diff and nightly review pages written; two-seed guard at the final revision killed at 300 s and reported as incomplete.
- 2026-11-30: owner-label judge 1/10 exact; gate not met. Owners' two nightly mornings reviewed through `review-day-*.html`.
- 2026-11-30 iteration: commits `8845748a` and `8ba78818`; data-first recall fix; per-item `DIAGNOSIS.md`; phone correction 21→22 not 15→22; nightly-only two-seed guard equal on 2 days/4 frames; native preview-grid crop. Gate still 1/10; ranking failure reported with numbers.

## Recall
### 2026-11-30T03:46:57+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-30T03:46:57+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/evidence/cut-truth/{KICKOFF-BUILD,RULING-KICKOFF-BUILD,DESIGN-DELTA-BUILD,RULING-DELTA-BUILD}.md` (main checkout, untracked).
- `harness-local/agent-workflow/evidence/cut-truth-build/{EVIDENCE,JUDGE-TABLE,DELETION-LEDGER,REEL-DIFF,SELF-REVIEW,TWO-SEED}.md`, `review-day-2026-11-2{8,9}.html`, `reel-base/`, `reel-branch/`, four probe scripts.
- Worktree `/Users/dkat/Documents/cs/thedailytea-wt/cut-truth-build` on `lane/cut-truth-build` at 42ea7bbb; product changes uncommitted. No harness task file was created in the worktree.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The editor states ordered endings and the measured page picks one with a structured reason. | `memguard.sh 2500 300 uv run pytest -q backend/tests/test_curated_cut_truth.py backend/tests/test_curated_body_cut.py backend/tests/test_curated_breaks.py backend/tests/test_curated_desk_rules.py backend/tests/test_curated_emitters.py` | 74 passed, 73.87 s; see `cut-truth-build/EVIDENCE.md` | Does not prove the owner's marks are hit (1/10). |
| Nightly 28 lead prints on two pages with one continuation; nightly 29 is byte-identical. | `cut-truth-build/reel-branch/diff.jsonl` and `day-2026-11-28-a4.json` | lead 581 words, pages 9-10; 0 diff rows for day-29 | Other cuts are desk forms without body primitives; phone pages grew 15 to 22. |
| Static checks pass on the final revision. | `ruff check`, `ruff format --check`, `lint-imports`, `check_sizes.py` | all pass; 0 size problems | Whole-repo pyrefly still has one pre-existing error at `test_curated_score_flatplan.py:168`, proved at base. |
| Nightly-only two-seed byte guard is green. | `PYTHONHASHSEED=0/1 memguard.sh 3000 300 uv run python probe_two_seed_nightly.py . --out nightly-seed<N>.json` | EQUAL True; 2 days, 4 frame hashes | Does not cover the other ten corpus days. |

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
- Owner-label gate fails: 1/10 exact, below the brief's ≥8/10 and worse than base 3/10. `DIAGNOSIS.md`: 8/10 targets are already candidates and inside capacity; latest-first ranking picks a later non-owner end. Existing break signals do not separate the marks. Reaching 8/10 needs a ruling on label-derived style input or a gate change.
- Nightly-only two-seed guard is green (2 days, 4 frame hashes); the earlier 12-day guard timed out and was replaced.
- Phone reel grew 21→22 pages on day-28 (corrected); A4 unchanged at 14. Owner review of the native pages still needed.

## Terminal Status
- **Current state:** EVIDENCE-2 exit after the ruling's three cheap probes; product stays committed at `8ba78818`; no product edit in this iteration; gate not met and blocker open.
- **Next action:** manager takes the ear question to the owner; no further work from this lane until a ruling.
- **PR:** none
- **Merge commit:** none

## Verification

Lane ran no `make verify-fast` and no `make verify-full`. Exact focused commands and results are in `cut-truth-build/EVIDENCE.md`.
