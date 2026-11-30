---
id: TASK-DK0485
title: "Give each article one honest editorial cut"
owner: "Dhruv Khatod"
branch: ""
base: "8261d4f0e0f18e814974b7972ad5d256f9605073"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-28"
updated: "2026-11-28"
---

## Goal

Every printed article has one editor-owned cut: full, or an edited cut at a scored natural break, with an honest printed/total minutes label. The flow renders that cut; it does not decide it. Done means the real engine composes a News lead this way on A4 and phone, and the seven current preview authorities collapse into that one decision.

## Non-goals

No exact paragraph resume in the Reader (that stays a separate seam). No change to desk order, art moves, FormRoute, regulars, or the pinned Reader candidate (DK0477). No new reader setting. No CSS text shrink.

## Definition
- **Assumptions and readings:** "Honest" means a reader never sees a one-paragraph teaser with "continue". Short and medium articles print in full. A long article over budget ends at a natural section break. I read "budget" as the editor's existing sitting-time ledger. Page fit may choose an earlier legal break. It must not own the editorial cap.
- **Questions asked:** The owner chose (2026-11-28) an edited cut at a natural break, honestly labeled, with short and medium articles in full. `mixed.html` and the DK0478 reading-depth board are mockups, not specs. A4 and phone are judged equally. Weak content is demoted with a reason. Order: BodyCut first, then FormRoute (AniList programme + recipe Procedure), then a Ranking regular.
- **Beyond the ask:** An editor cuts at a point that reads as an ending: a section end or a turn in the argument, not a page edge. Make the cut a typed, inspectable decision with a structured reason, so a second house style can reuse it. Measure the drop in authority sites (7 -> 1) as the extensibility win.
- **Raw material:** The EngineMap report (`harness-local/agent-workflow/evidence/engine-extensibility-map/REPORT.md` sections 4 and 10). The preview authorities: `flow/preview_cut.py`, `flow/settlement.py:74`, `contracts/minutes.py`, `services/curated_compose.py`, `rules.json` fit move, `words.json:29`, `flow/pieces.py:365`. The breaks that are produced but not consumed: `facts/breaks.py`. Saved corpora: the five real-route base cases.
- **Method and tools:** First draft a gated ADR amendment to ADR-0088 for the cut contract and the schema version. Then use red consumer tests on real saved corpora, then implement through the editor and the ledger, then render real A4 and phone output. Use a Hy4 builder and a separate Hy4 reviewer.
- **Independent proof:** A same-corpus, same-style before/after on A4 and phone: printed words per feature, the cut lands at a legal scored break, the label minutes match `printed_words_by_item`, and no one-paragraph teasers remain. Negative controls: a quiet day, a crowded day, an imageless prose day, a quote/list boundary, an image that would end the prose, and a fit that forces an earlier break. A reviewer who did not build it reads the rendered pages at normal size.
- **Rewritten ask:** Replace preview-then-continue with one editor-owned BodyCut per article: full when it fits, otherwise an edited cut at a scored natural break with an honest "Printed X of Y min" label. Prove it on real corpora, on A4 and phone, against the negative controls above.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A reader of a generated issue reads a substantial, complete-feeling News lead and sees honest minutes.
- **Plausible failure:** Fit silently cuts earlier than the editor decided while the label keeps the editor's minutes. Or an image ends the prose scan. Or the ledger prices different blocks than the ones that printed.
- **Falsifier:** Compare emitted blocks with the editor's cut and `printed_words_by_item` for each frame. Mutation controls: a lost block, a duplicated block, a cut at a non-break.

## Plan
1. Design and draft the ADR (read-only, Hy4 EngineMap resumed). Owner reviews.
2. Red consumer tests on saved corpora; implement BodyCut in editor/ledger; flow renders it.
3. Before/after render on A4 and phone, run the negative controls, and get an independent review.

## Progress
- 2026-11-28: Task opened after EngineMap audit; owner agreed order BodyCut -> FormRoute -> Ranking regular.
- 2026-11-28: BodyCutBuild (hy4 b67d11dc) done on lane/bodycut (bd6d02b5, 2f5f8628, c09ddcc2; worktree thedailytea-wt/bodycut). Acceptance conditions 1-12 green per the lane; manager re-ran `uv run --project backend pytest backend/tests/test_curated_body_cut.py -q -p no:randomly` in the worktree: 16 passed. Proof sheet harness-local/review/shots/bodycut/OPEN-ME.png viewed by the manager.
- 2026-11-28: Manager review finding: with whole mediums printed, source furniture reaches the page across 4 A4 pages of the CNN medium ("CNN values your feedback", ad-feedback form, share/app/terms link lists). Pre-existing extraction defect (DK0450/DK0454 family), hidden before by the one-paragraph preview. BodyCut is correct, but merging it makes that junk reader-visible → merge blocked until body cleaning lands (BodyClean task, queued).
- 2026-11-28: Deviations accepted as follow-ups (BodyCut tidy): editor internals default `cut_rule=HOUSE_RULE` (plan.py:54,154; desks.py:15; modes.py:72,112; compose passes `cut_rule or HOUSE_RULE`) instead of a required style key; `preview_paragraphs` plumbing remains; schema 5 does not yet refuse `preview`; the book check does not lower a cap on a fit conflict.
- 2026-11-28: BodyCut tidy (6967ce22 on lane/bodycut): style `body_cut` is the only cut source; preview plumbing removed (rg → 0); v5 refuses preview with `limit.preset.preview`; Morning tea → auto with time/lean/medium unchanged; book lowers the cap (stubbed renderer falsifier; no real conflict in 5 cut-bearing corpus days on A4/phone); review bundles removed. test_curated_body_cut 19 passed (manager re-run). Open: 5 failures already failing at c09ddcc2 (4 test_curated_ledger_fit, 1 body-picture width), so triage them before merge.
- 2026-11-28: BodyCut triage (cfa8b77c on lane/bodycut): the 5 red tests were BodyCut-caused, not pre-existing (base 8261d4f0: 5 passed; bisect: bd6d02b5 for 4 ledger-fit cases, c09ddcc2 for the picture case). Test-only rewrite prices the one cut at every fit step and names caption atoms (amendment 13 §4/§5); manager reviewed the diff. Param IDs are now [-1.0]/[0.0]/[1.0]. 5 IDs + 83 file tests passed. Merge note: commit the untracked `docs/adr/0088-amendment-13-one-honest-cut.md` with the lane.

## Recall
### 2026-11-28T18:51:51+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
| One editor-owned cut decides how much of a long read prints; mediums print whole | `uv run --project backend pytest backend/tests/test_curated_body_cut.py -q -p no:randomly` (thedailytea-wt/bodycut) | 16 passed (manager re-run); lane: 224 passed in 9 changed/consumer files | no full backend suite or Playwright (manager batch gate pending) |
| The label states the printed body truthfully | harness-local/review/shots/bodycut/OPEN-ME.png | "Printed 5¾ of 55 min · the rest in Reader", 1,398 keyed A4 body words of 12,940 | label design is not judged (art study) |
| Printed mediums are clean reader text | OPEN-ME.png, fullstory 16 Nov CNN medium | FAILS: source furniture prints on 4 A4 / 7 phone pages | blocked on BodyClean |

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
- Source furniture in printed bodies (BodyClean task) must land before this merges.

## Terminal Status
- **Current state:** built and reviewed on lane/bodycut; merge blocked on BodyClean.
- **Next action:** BodyClean task; BodyCut tidy follow-up; then the manager batch gate.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
