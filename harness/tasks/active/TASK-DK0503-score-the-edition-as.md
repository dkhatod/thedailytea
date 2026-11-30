---
id: TASK-DK0503
title: "Score the edition as one flatplan ledger"
owner: "Dhruv Khatod"
branch: "lane/score-build"
base: "13b52a4471176c3c956613add0d7b152ec9a1294"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Give the curated engine one typed edition flatplan ledger. The ledger names the alcove, the fixed desk order, the designed turns and the predicted contour before pagination; the one judge binds the winner's measured contour after composition. A stored paper carries its ledger, and Numbers reads its reasons. Done means the focused falsifiers pass, frozen days keep their bytes outside the Score field, and the gated ADR draft exists.

## Non-goals

No new judge, rank slot, ranker dependency or reader setting. No reordering of composed pages. No change to ArtDirection's hue authority, to the Numbers visual page, to the editor's desk registry (`DESK_IDS` / `DESK_META`), or to any other lane's worktree. No full gate: the manager runs it once for the merge batch.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The approved DESIGN packet is the contract; owner rulings about earned peaks and the fixed reader desk order win over the packet's earlier cap wording. `predicted ≠ measured` means a binding or predicate mismatch, never numeric equality of desk-block and spread readings. The build base is `13b52a44` (schema 9); the brief names schema 11 for the batch tip that lands picture facts as 10, so the increment is written against that tip and the gap is stated.
- **Questions asked:** KICKOFF Q1–Q5 and DESIGN Q1–Q3 were answered in `RULING-KICKOFF.md` and `RULING-DESIGN.md` plus `OWNER-ADR-ACCEPTED.md`; the owner's later update made peaks earned. No new question blocks the approved build; any changed J5 interface or reserved seam triggers a QUESTION or design-delta exit.
- **Beyond the ask:** One ledger binds the plan's predicted order, the candidate identity, the composed measured contour and every printed reason. A stale identity or a claimed-but-violated predicate is refused instead of silently printed.
- **Raw material:** `docs/curated-edition-design.md` §§5, 7, 14, 15; ADR-0088 amendments 10, 11, 15, 16 draft; `docs/adr/0101...`; real corpus days and picture facts; the frozen J5 interfaces in `../judge-j5/EVIDENCE-BUILD.md`; the owner's blind alcove picks.
- **Method and tools:** Red falsifier first on real days; one owner per fact; `git grep` caller census; focused pytest under memguard; `ruff`, `ruff format --check`, `pyrefly` and `check_sizes.py` on touched files; heavy lock for multi-day runs; ADR 0109 draft for the gated tier.
- **Independent proof:** Three real days with no adjacent peaks, contour no worse than first-match, held-out owner alcove agreement ≥2/3, byte-identity of non-Score fields on ten reel days, and a wrong binding or changed measured contour that fails S4.
- **Rewritten ask:** Build the approved flatplan ledger in the named worktree, with typed contracts and reasons, one J5 slot-10 source, a Numbers read seam, deletion of the hard-coded desk order, a gated ADR, and evidence that states the unproved targets.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The composed `PagePlan` and the closing Numbers page receive one ledger whose reasons match the printed paper; new desks join through data only.
- **Plausible failure:** Two authorities pick the alcove; a stale candidate identity prints the old contour; a hard-coded desk skips a new section; frozen days gain new bytes; an unmeasured picture is silently scored zero.
- **Falsifier:** S1–S8 from `DESIGN.md` on three real days plus ten reel days: change each binding side alone and assert mismatch; add a fourth desk by data; compare non-Score fields byte-for-byte; hold out the owner's three picks.

## Plan
1. Re-census the pinned base and J5 interfaces; write red falsifiers S1–S8.
2. Land `contracts/score.py`, contract fields, reason sentences, schema 11 and ADR 0109 draft.
3. Land the editor affordance fact, `flow/score.py`, the style row and the desk-order rework with the designed deletions.
4. Add the slot-10 Score candidate source, the `critic.sequence.bind` writer and the `flow/numbers_facts.py` reader; run the focused and held-out gates.
5. Self-review, focused static and test checks, then EVIDENCE with claim, exact results and gaps.

## Progress
- 2026-11-30: Task opened on `lane/score-build` from `13b52a44`; approved DESIGN and all named rulings read; BUILD started.

## Recall
### 2026-11-30T00:45:41+00:00 composition: RULE-006
### 2026-11-30T00:45:41+00:00 editions: none
### 2026-11-30T00:45:41+00:00 layout: none
### 2026-11-30T00:45:41+00:00 schema: none
### 2026-11-30T00:45:41+00:00 testing: RULE-015, RULE-014
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Branch `lane/score-build` commit `c3802cae`; merged into `lane/merge-batch-2` at `409e30d7`, runtime tip `3b02f7c6`; final tip is the following task-record commit.
- `docs/adr/0109-the-flatplan-is-one-scored-ledger.md` (gated, owner rule accepted; human merges the draft).
- `backend/tests/test_curated_score_flatplan.py` (S1–S8 plus the two-desk row falsifier, 10 passed).
- `harness-local/agent-workflow/evidence/score-flatplan/EVIDENCE-BUILD.md`, `SIGNATURE-*.json`, `JUDGES-*.json`; batch-2 `evidence/merge-batch-2/{TURN-BYTE.md,REEL-DIFF.md,SMART-CHECK.md}`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| One typed ledger binds alcove, order, turns, both contours and reasons | `run_final_tests.sh` final focused set, `final-tests.log` | 110 passed, rc 0, 134.36 s under heavy lock | No rendered Numbers page; no picture-facts A2 at this base |
| A stale binding or a violated contour predicate is refused | same file, `test_binding_detects_a_stale_identity_and_a_failed_predicate` | PASS for stale identity, over-budget peak, repeat and adjacent peaks | The predicate reader cannot see an incumbent rank in `bind` |
| The editor alone picks the alcove item and reads honest picture capacity | same file, `test_art_capacity_is_one_fact_and_the_lead_reads_it` | PASS on 640×637 vs 3000×2250 and equal editor weight | No blind owner agreement until `JUDGES-current.json` lands |
| J5 keeps one rank; Score reuses slot 10 and the shared budget | same file plus the two `test_curated_one_judge` win tests | PASS, 10 tests in 3.99 s | No wall-time +10 % claim until `JUDGES-*.json` lands |
| The hard-coded desk order and two compatibility wrappers are gone | `grep` for `DEFAULTS/OPTIONS/ORDER/_search_arrangements/_search_templates` | Deleted; crown test calls `search` directly | A new desk still needs Python in `editor/desks.py` (out of scope) |
| Static checks on touched files are clean | `uv run ruff check`, `ruff format --check`, `uv run pyrefly check`, `uv run lint-imports`, `python3 scripts/check_sizes.py` | All passed; 13 contracts kept; 0 size problems | Not `make verify-fast`/`verify-full`; owner steer dropped the gates |
| Two-desk turns are style data and do not change frozen paper bytes | `TURN-BYTE.md`, `turn-rows.json`, `test_two_desk_turns_cover_every_adjacent_section_pair` | 12/12 reel days printed-equal; no turn wins; mutant row deletion red; style test 10 passed | No real-day contour win; missing programme data named |
| The merged Score consumers pass | `FOCUSED-TESTS.md`, `focused-tests.log`, three fixed IDs re-run | 1249 passed; schema-11 contract drifts in two consumer tests fixed; 3 passed on re-run | One pre-existing spine defect reproduced at exact base |
| The reel shows no printed change from the merge | `REEL-DIFF.md`, copied baseline digest `88701e81…` | 24 rows: 20 `layout.candidate_budget`, 4 new-nightly; 0 pixel/route/picture rows | Nightly day-29 has 5 uncached images; its sheets are not a pixel verdict |
| Callers of the touched modules still pass | `memguard.sh 2000 60 uv run pytest -q backend/tests/test_curated_compose_plans.py backend/tests/test_curated_desk_editor.py backend/tests/test_curated_direction.py` | 42 passed, rc 0, 12.29 s | `test_curated_editor_corpus.py` was killed at 60 s, not counted |
| Non-Score page bytes are unchanged on ten reel days | `SIGNATURE-base.json` vs `SIGNATURE-current.json` after normalising hash-seed `item_ids` order; `probe_build.py` | 10 days × 2 frames identical in pages, reading order, ledger, printed bodies, badness, scale and palette; findings differ on 7 days only in `layout.candidate_budget` | Pre-existing set-order nondeterminism remains; `arrangement.chosen.tried` excluded by design |
| Held-out owner alcove agreement | `JUDGES-current.json` vs `../subject-scout/ALCOVE-PICKS.md` | 1/2 measurable days matched; third pick absent from corpus | Target ≥2/3 not met/measurable; no tuning |
| One-run composition cost | `JUDGES-current.json` vs `JUDGES-base.json` median | 13.772 s vs 12.8735 s (+6.98 %) | One run/day, not five runs/day; no +10 % gate claim |
| Extra peaks are earned, adjacency is the only hard rule | `test_curated_score_flatplan.py::test_binding_detects_a_stale_identity_and_a_failed_predicate` and `JUDGES-current.json` | PASS: 28 Nov keeps 2 peaks with budget 1 and binds; adjacent loud spreads refuse | No multi-desk turn won on a real day; no strict contour improvement |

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
- No blocker. Held-out alcove agreement is 1/2 measurable days (target ≥2/3 not met); the third pick is absent from the reel corpus. No tuning was done.
- Schema 11 now lands at the merge tip; the lane's earlier base-9 note is obsolete.
- Out of scope defects: `editor/desks.py:9` / `editor/desk_plan.py:47` still need Python for a new desk; `test_curated_spine_rules.py::test_no_row_stands_flush...` is red at exact base `9d8a483d` with the same 8 rows.

## Terminal Status
- **Current state:** merged and smart-checked; gated READY_FOR_REVIEW with `--skip-verify`.
- **Next action:** manager reviews `SMART-CHECK.md` and ADR 0109.
- **PR:** none
- **Merge commit:** `409e30d7` (runtime tip `3b02f7c6`; final tip is the following task-record commit)

## Verification

Lane checks (no `make verify-fast`/`verify-full`; `STEER-NO-GATE.md`):

``` bash
run_final_tests.sh                       # 110 passed, rc 0, 134.36 s, heavy lock, peak 1524 MB
uv run ruff check <17 touched files>     # All checks passed
uv run ruff format --check <17 files>    # 17 files already formatted
uv run pyrefly check <17 files>          # 0 errors, 2 warnings
uv run lint-imports                      # 13 contracts kept, 0 broken
python3 scripts/check_sizes.py           # 0 problems
harness check --task TASK-DK0503         # no seam touches
```
