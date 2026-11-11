---
id: TASK-DK0084
title: "The first paper pours at the pace of the work"
owner: "Dhruv Khatod"
branch: ""
base: "ebb10cbbd0967a11728d678d285f7769d451c91e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

The preparing scene is the first paint after "Create my paper": the onboarding
page no longer renders a progress card, so no old screen appears before the
teapot. The tea level follows the work the worker actually does — a notch for
each source it fetches, an indeterminate climb while it composes — and the scene
reads as part of the app: warm paper, quiet type, hairline rules.

## Non-goals

Do not change the worker, the job queue, or any API shape. No migration, no new
progress column, no ADR. Do not touch the reader, the newsstand, or the failure
copy. Do not add a dependency or a second animation library.

## Definition
- **Beyond the ask:** Make the SSR path honest for a reader without JavaScript:
  the scene is server-rendered with the real stage and, when the edition lands,
  a working link to it — the deleted card was that fallback. Keep reduced motion
  a still, truthful cup instead of a frozen animation.
- **Raw material:** `frontend/src/routes/onboarding/+page.server.ts` (which data
  the progress stage can carry), `backend/app/services/refresh.py` (sources are
  fetched concurrently, one at a time, each writing a `source_runs` row that
  flips `running` → `ok|partial|failed`), `SourceOut` in `openapi.json`
  (`last_run_at`, `last_run_status`), `frontend/src/lib/onboarding/pour.ts`, and
  `frontend/src/lib/onboarding/PreparingScene.svelte`.
- **Method and tools:** TDD for the progress model (pure module), then the
  layout/scene rework. Reuse `pourStep`, `surfY`, `ribbon` and the app's `--pp-*`
  tokens. Vitest for the pure model and server-render tests; svelte-check for
  types. Verify the flash is gone by asserting the progress stage's server HTML
  contains the scene, not the card.
- **Independent proof:** New tests must fail before the change: a render test
  that the progress stage server-renders the scene (and no percent card), a unit
  test that a source flipping to a terminal run raises the pour target, and one
  that the last stretch is indeterminate rather than a fake percent. Existing
  `pour.test.ts` and `onboarding/*.test.ts` stay green.
- **Rewritten ask:** Stop the old progress screen showing between onboarding and
  the pouring scene, delete that card, and make the pour track the worker's real
  progress in a scene that looks like it belongs to the app.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Pure progress model (`frontend/src/lib/onboarding/work.ts`): job state plus
   the paper's source runs → stage, done/total, honest label and a pour target.
   Tests first, including the stale-run and no-sources cases.
2. Onboarding load returns the scene's data for the progress and ready stages;
   the page stops rendering progress/ready sections and the dead polling helper
   moves with it. The layout derives the scene from the route data.
3. Rework the scene: smaller sheet, status and rule as printed furniture, a
   notch per fetched source, an indeterminate composing pass, then the landing
   and the reader link. Delete the window-event channel if the derived path
   covers every transition.

## Progress
- 2026-10-31: Owner chose source-run progress (no backend change), deletion of
  the old card (SSR the scene), and a scene layout rework. CI drift in
  `.github/workflows/verify.yml` (pyrefly missing the `frontend/scripts/**`
  exclude the Makefile already had) fixed in the same session.
- 2026-10-31: Root cause of the flash: `Create my paper` is a plain form POST, so
  the redirect loads a fresh document whose SSR HTML is the progress card; the
  scene only mounted after hydration. The card is the flash.
- 2026-10-31: Built. `work.ts` turns the job state plus the paper's latest source
  runs into a stage, a real count and a pour target; `aimFor` adds the creep that
  keeps the cup moving between counts. The load returns `reveal` on progress and
  ready, the page renders no card, the layout derives the scene from
  `page.data` and owns only the hold/navigate/lift episode. The scene was
  reworked around a printed foot: headline, hairline rule (indeterminate while
  composing), count.
- 2026-10-31: Two bugs the tests caught: a `$effect` cleanup cancelled the hold
  timer the same effect had armed, and `cancelAnimationFrame` in `onDestroy`
  broke server rendering (Svelte runs onDestroy during SSR). Both captured.
- 2026-10-31: `tests/onboarding.e2e.ts` passes 4/4, including the no-JS case that
  proves the scene is server-rendered and the full @smoke journey.
- 2026-10-31: Screenshot review (desk 1440x900, phone 390x844, in
  `harness-local/scratch/scene/`) found the reworked scene had lost the original's
  style: the kettle sat fully on the sheet as a sticker, a stray line ran from
  the rim off-sheet (a `slice(0,-2)` bug in the cup outline helper), and the cup
  had lost its ink outline. Fixed by restoring the cropped kettle (frame-break,
  `translate(106.8,94.8) rotate(17) scale(1.35)`), deriving the cup and its
  outline from the pour constants (`cupBody`/`cupSides`/`cupRim`/`cupHandle`),
  ending the stream at the front lip, and moving the paper's identity into the
  sheet's caption. The cup also moved up (RIM 328) so the caption's pixel-floored
  type cannot collide with it on a phone.

## Recall
### 2026-10-31T18:03:18+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-10-31T18:09:19+00:00 ci: RULE-004, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/onboarding/work.ts` — the progress model (job state + source
  runs → stage, count, pour target, creep).
- `frontend/src/lib/onboarding/PreparingScene.svelte` — the reworked scene.
- `frontend/src/routes/onboarding/+page.server.ts` — returns `reveal`.
- `frontend/src/routes/+layout.svelte` — renders the scene from `page.data`;
  owns the departure episode only.
- `docs/onboarding.md` §3 — describes the scene and where its progress comes from.
- `.github/workflows/verify.yml` — pyrefly excludes now match the Makefile.
- Tests: `frontend/src/lib/onboarding/work.test.ts`,
  `frontend/src/lib/onboarding/PreparingScene.render.test.ts`,
  `frontend/src/routes/onboarding/{load,render}.test.ts`,
  `frontend/tests/onboarding.e2e.ts`.

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass on the final revision (774 passed, 6 skipped; svelte-check 0 errors,
    0 warnings); `make verify-docs` also passes
- kind: command_ran
  command: cd frontend && npx vitest run
  result: pass (951 tests, 96 files, final revision)
- kind: command_ran
  command: cd frontend && npx playwright test tests/onboarding.e2e.ts
  result: pass (4/4 on the final revision, including the no-JavaScript case)
- kind: criterion_met
  criterion: No old screen appears before the tea pouring scene
  evidence: the progress stage renders no progressbar/card
    (`render.test.ts`), and the scene is in the server HTML
    (`PreparingScene.render.test.ts`, no-JS e2e)
- kind: criterion_met
  criterion: The tea level follows the work the worker does
  evidence: `work.test.ts` (a finished source raises the target, composing has no
    fraction) and the scene prints the count it knows

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
