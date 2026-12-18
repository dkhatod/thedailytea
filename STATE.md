# STATE — lane ci-green-after-land74-1

**Status: fixes committed on branch `lane/ci-green-after-land74-1` (no merge, no push).**
Base: `origin/land/final5` @ `9c079cb3b`; worktree `/tmp/wt-cgal74`; brief
`harness-local/agent-workflow/briefs/ci-green-after-land74-1.md`.

## What is done
- `frontend/node_modules` tracked symlink removed from git; `.gitignore` now ignores `node_modules` with or
  without a trailing slash. Fresh clone at the lane tip + `uv sync --locked` / `make docs-drift` / `npm ci` is
  clean (`git status --porcelain` empty).
- `frontend/tests/read-path.e2e.ts` now visits `/papers/placed/editions/45` (the surviving fixture) instead of
  `/papers/demo/editions/42` (removed in `d40c03c0e`; SSR answered 404 before the fallback could render).
  `read-path.e2e.ts` 3/3 and `npm run test:e2e:smoke` 12/12 green.
- `backend/vulture_whitelist.py` whitelists 8 false positives from `page-plan-wire-1-pass3` (2 FastAPI route
  handlers + 6 test-facing projection/walk symbols); `backend/vulture_baseline.txt` shrunk 459 -> 451 rows.
  `make verify-static-changed BASE=db5085eb…` now green; `vulture_ratchet.py` 0 new, 0 removed.
- `make tip-audit ARGS=--require-tip` is 82/83 with tree clean; the one red is the stale `evidence/suite_green.json`
  (digest from `cf67759f2`), which only the lander's `make land-suite` on the merged tree can re-earn.

## Next command
`git -C /tmp/wt-cgal74 log --oneline -1` and the lane report; lander merges, runs `make land-suite` at the merged
tip, commits the receipt, then pushes.

## Open question
None in the fix; the next `verify.yml` push at `BASE=db5085eb` falls back to `make verify-fast` + `make tests-fe`
inside owner-tests (deleted files in the compare range), so its log must show that fallback green plus the fresh
land-suite receipt.

## Last thing that worked
Fresh clone + workflow steps clean; `read-path.e2e.ts` green at the fixed tree and red at `d40c03c0e`; static
stage green after the whitelist; baseline rederived byte-identical; seam gate passed.
