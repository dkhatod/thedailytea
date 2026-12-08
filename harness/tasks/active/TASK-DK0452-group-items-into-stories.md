---
id: TASK-DK0452
title: "Group items into stories"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0449", "TASK-DK0451"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

The editor groups items from different sources into stories with a conservative lexical match (precision ≥ 0.95 on a hand-labelled pair set), scores each story once, prints its principal once with the other members' own headlines under ALSO (owner, 22 Nov; ADR a10 §4) for the other members, and the judge finds no story printed twice on any corpus day.

## Non-goals

No embeddings or new dependency. No merging within one source beyond today's `dedup.py`.

## Definition

- **Assumptions and readings:** ADR amendment 10 §4. The live day prints the air-traffic story about five times across desks.
- **Questions asked:** The owner agreed 'no repeats'; the story-level reading was delegated and is recorded in the ADR.
- **Beyond the ask:** Use coverage across sources as an importance signal, as an editor would, and show the reader the grouping.
- **Raw material:** Item titles, decks and dates of every corpus day; `editor/dedup.py`, `editor/signals.py`, `editor/desk_plan.py`.
- **Evidence so far (22 Nov):** gold pairs `harness-local/corpus/labels/story_pairs.gold.jsonl` (58 positive, raw κ 0.895); study `harness-local/agent-workflow/evidence/r11-stories/study.md` (IDF title+deck ≥ 0.335: 25/0 on gold, R .431; Jaccard .889/.276); blind precision on its 54 real-day proposals: 54/54, Wilson lower 0.934, 17/17 groups pure.
- **Method and tools:** Label same-story pairs from the corpus days; token-set match with distinctive-token weighting and a 72 h window; tune the threshold for precision first.
- **Independent proof:** Precision ≥ 0.95 and recall reported on the labelled pairs; the judge's repeat check passes; the reviewer confirms no hidden distinct story on the live day.
- **Rewritten ask:** Group cross-source items into stories conservatively, print each story once with the other members' own headlines under ALSO (at most 3, then "+N more · in More, p. X"), and prove precision with blind labels on the grouper's own proposals.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Desk selection, the cover's picks, and the reader's 'Also covered' line.
- **Plausible failure:** Two different stories that share a name ('Nvidia') merge and one disappears.
- **Falsifier:** The labelled set includes same-entity different-story pairs; each must stay apart.

## Plan

1. Label pairs; write the matcher and its precision test.
   - Phase 1 (Stories, 22 Nov): port the study's frozen lexical rule to a pure
     `editor/stories.py`; prove it with synthetic falsifiers and a private-corpus id/label test.
     `Story` stays in that module until the phase-2 plan needs to carry it (contracts are a seam).
   - Ruling resolved 2026-11-22: the six same-source co-member pairs were blind-labelled
     `same_event`; principal-by-longest-body with a pairwise source guard is adopted. The
     earlier fork and measurements are in `harness-local/inbox/oaknova.md`.
2. Add stories to the editorial plan (schema version), with `Reason(editor, story_member)`.
3. Print the 'Also covered' line; flip the judge's repeat check.
4. Dedup requirement from Labels: an AniList catalog record seen from two accounts (for example the same season on two users' lists) is one record. Collapse it in `editor/dedup.py` by canonical record id, not as a story (`harness-local/corpus/labels/anilist_dupes.jsonl`).

## Progress

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.
- 2026-11-22: Phase 1 done except the recall target. New pure grouper and tests; 7/7 synthetic
  tests pass; corpus test has 0 gold false positives and 0 unlabelled pairs but recall
  21/58 = 0.362, so its `>= 0.40` assertion fails. Ruling requested from OakNova. Phase 2 —
  scoring each story once, the ALSO print, the judge's repeat check and the live-day review —
  is not done. Details: `harness-local/agent-workflow/evidence/r11-stories/phase1-handoff.md`.
- 2026-11-22 (phase 1b): OakNova ruled that pairwise source admission may be adopted only if
  its six implied same-source pairs are truly one story. All six were labelled blind from
  frozen engine cards (`origin: stories-1b` in `story_proposals.labels.jsonl`) and all six are
  `same_event`. Adopted principal-by-longest-body + pairwise source guard; corpus recall is
  24/58 = 0.414 with 0 gold false positives and 0 unlabelled pairs. 18/18 named tests pass;
  ruff, pyrefly, lint-imports and check_sizes pass. Phase 2 remains unstarted.

## Recall
### 2026-11-21T16:48:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A pure cross-source grouper with the named pairwise source guard exists in the editor layer | `uv run lint-imports`; `wc -l backend/app/curated/editor/stories.py` | 13 contracts kept, 0 broken; 220 lines (< 300) | That a plan or a page consumes it; phase 2 is not done |
| The synthetic falsifiers pass, including the pairwise guard | `harness-local/agent-workflow/memguard.sh 1500 300 uv run pytest -q backend/tests/test_curated_stories.py backend/tests/test_curated_editor_dedup.py` | 18/18 pass: 8/8 new synthetic tests, 10/10 dedup tests; two BBC items join only when each matches the Verge principal | Behaviour on real pairs outside the six newly labelled ones |
| No gold-negative pair is grouped | `backend/tests/test_curated_stories.py` -> `false_on_gold`; private `measure_1b.py` | 0 among 58 positives and 382 negatives over six days | Precision outside the gold and blind label files |
| No unlabelled grouping passes silently | `backend/tests/test_curated_stories.py` -> `unlabelled`; private `measure_1b.py` | 0 grouped pairs outside gold and proposal labels; 59 grouped pairs total | Correctness of the blind labels; no second annotator labelled the six new pairs |
| Gold recall meets the measured 0.40 target | `backend/tests/test_curated_stories.py` -> `recall`; private `measure_1b.py` | 24/58 = 0.413793 with principal-by-longest-body + pairwise source guard; ratchet set to `24/58` | That recall holds on unlabelled days or that the six new labels are correct beyond one blind annotator |
| Static checks pass on the final revision | `harness-local/agent-workflow/memguard.sh 1500 300 uv run ruff check .`; `... 2000 420 uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'`; `... 1200 180 uv run lint-imports`; `... 1200 180 uv run python scripts/check_sizes.py` | ruff all passed, pyrefly 0 errors, 13 contracts kept, 0 size problems | The full merge gate, frontend, e2e, OpenAPI and Docker (not run in phase 1b) |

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
- None for phase 1b. OakNova ruled the recall fork on 2026-11-22; phase 2 wiring is a
  separate task and needs Ledger's contract changes.

## Terminal Status
- **Current state:** Phase 1 complete. Candidate rule adopted after six blind same-source
  labels; 18/18 named tests pass, recall 24/58 = 0.414, static checks pass.
- **Next action:** Phase 2 after Ledger commits: score each story once, add `Reason(editor,
  story_member)` to the plan, print ALSO, and flip the judge's repeat check.
- **PR:** none; no commit by this delegate.
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
