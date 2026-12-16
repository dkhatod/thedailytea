# STATE — lane demo-name-removal

**Branch:** `lane/demo-name-removal` off `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-demo` (coworktree, shares node_modules + `.env`).

**Next command:** finish the leftover sweep (`be-ambitious` findings in the worklog), run
`make verify-changed BASE=8c4d8e04f`, `check_sizes --changed 8c4d8e04f`, `static_delta --base 8c4d8e04f`,
re-derive at the final commit, `make tip-audit ARGS=--require-tip`, then complete the report.

## What exists

- `flipersome's Daily Tea` → `My paper` in the 5 tracked places: `frontend/src/lib/server/fixtures.ts:334`,
  `frontend/src/lib/layout/types.ts:456` (docstring), `frontend/src/lib/layout/EditionPage.render.test.ts:30`,
  `frontend/src/routes/papers/edition.e2e.ts:25` and `:105`. Chosen over `The Daily Tea` because the
  h1 is `profiles.name` and the backend's `DEFAULT_PAPER_NAME` is `My paper`; `The Daily Tea` is also the
  toolbar wordmark on the same page, so `toContain("The Daily Tea")` would pass on the wordmark and pin nothing.
- Deleted `docs/images/first-edition-demo.png` and `docs/images/first-edition-fast-demo.png` — tracked,
  0 references in any tracked file (no ADR/doc names them), added by `0353721ab Make first edition available
  for a visual demo`.
- Listed-not-deleted: `backend/_beat_demo.py` (one-off curated beat script, referenced only by
  `scripts/check_sizes.py:93` EXEMPT), `frontend/src/lib/curated/fixtures/beat-demo.json` (its output,
  referenced only by that script), `backend/tests/fixtures/plan_demo.json` + `plan_artpaper.json`
  (unreferenced 644 KB snapshots of the "demo paper"/"art paper" measurements, tied to ADR prose).
- Brief premise correction: commit `299545c36` ("the sample edition is gone") is **not an ancestor** of
  `origin/land/final5`; the sample editions (`SAMPLE_EDITIONS=1`, `fixtures.ts` DEMO/QUIET/LIMITED,
  `edition.e2e.ts`) are still active and referenced. Left as-is (out of scope: only flipersome + unreferenced).

## Last thing that worked

- Red: `fixtures.ts` alone changed → vitest 1 failed | 33 passed (34) at `EditionPage.render.test.ts:30`.
- Green: all 5 updated → vitest 34 passed · `npm run check` (svelte-check) 0 errors, 3 warnings (same as base).
