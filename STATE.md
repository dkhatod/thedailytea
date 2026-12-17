# STATE — lane demo-name-removal

**Branch:** `lane/demo-name-removal` off `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-demo` (coworktree, shares node_modules + `.env`).

**Next command:** `uv run python scripts/rederive.py` at the committed tip, then
`make tip-audit ARGS=--require-tip`, then write the report. No merge/push.

## What exists

- the demo paper name → `My paper` in the 5 tracked places: `frontend/src/lib/server/fixtures.ts:334`,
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
- Untracked `harness-local/agent-workflow/studies/` and `settings-{kept,letter,studio}/` listed for the
  manager, not touched; the one remaining untracked mention of the old demo name is
  `harness-local/agent-workflow/archive/2026-11/edition-locator-scope-plan.md:44`.
- Brief premise correction: commit `299545c36` ("the sample edition is gone") is **not an ancestor** of
  `origin/land/final5`; the sample editions (`SAMPLE_EDITIONS=1`, `fixtures.ts` DEMO/QUIET/LIMITED,
  `edition.e2e.ts`) are still active and referenced. Left as-is (out of scope: only the demo name + unreferenced).

## Verified at the code commit (`4d61505e7`)

- Red: `fixtures.ts` alone changed → vitest 1 failed | 33 passed (34) at `EditionPage.render.test.ts:30`.
- Green: all 5 updated → vitest 34 passed · `npm run check` (svelte-check) 0 errors, 3 warnings (same as base).
- `make verify-changed BASE=8c4d8e04f` green · static 6.0 s + tests 11.6 s = 20.8 s · 16 test files,
  24 Playwright e2e in `edition.e2e.ts` passed (9.3 s) · doc sweeps green (4 pre-existing STALE doc-currency lines).
- `make check-sizes-changed BASE=8c4d8e04f` exit 0, vacuous green (SCOPES covers `.py`/`.svelte`; this lane
  touched `.ts` + 2 PNGs).
- `make verify-static-delta BASE=8c4d8e04f` PASS: new 0; format/pyrefly/sizes 0 introduced, 0 pre-existing, 0 fixed.
- `make log-lint` at `d779501bd` exit 2: the `§10` census named 48 tracked logs, 29 red, and `demo-name-removal.md`
  was one of them (no rows for `make explain`, `make lanes`). The earlier sentence here — "22 pre-existing tracked
  logs; not among them" — quoted the separate `## LOG`-rule list (22 red, which does not name the new log) as if it
  were the `§10` census, and was wrong. Pass 2 adds the two `§10` rows (both `not_used`: the lane knew the kit and
  `git grep` answered); measured output at the pass-2 tip is in "Verified at the code commit" below.
