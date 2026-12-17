# STATE — lane demo-name-removal (pass 2: `lane/demo-name-removal-pass2`)

**Branch:** `lane/demo-name-removal-pass2` (continuation of `lane/demo-name-removal`, rebased onto the floor).
**Base:** `origin/land/final5` = `0aab0be8e`. **Worktree:** `/tmp/wt-demo2` (coworktree, shares node_modules + `.env`).

**Next command:** `make tip-audit ARGS=--require-tip` at the re-derived tip, then the report. No merge/push.
The `suite` check is the lander's: `make land-suite` on a clean tree rewrites `evidence/suite_green.json`'s digest.

## What exists

- **Blocker closed (`reviews/demo-name-removal.json`):** `§10` of `evidence/worklogs/lanes/demo-name-removal.md`
  now has rows for `make explain` and `make lanes` (both `not_used`: the log shows the lane knew the kit — it
  lists `make find`/`cost`/`verdict` — and `git grep` answered). `make log-lint` at `69282e59f`: exit 2
  (pre-existing reds only); §10 census 51 tracked logs / 31 red, `demo-name-removal.md` **not named** (it was
  48 / 29 with the log named at `d779501bd`); kit-verb coverage 20 of 23 blocks; `## LOG` 53 tracked / 24 red,
  not named either. The old STATE sentence quoted that separate `## LOG` list (22) as the §10 census; corrected
  here and in the work log §11.
- **The rename (unchanged, rebased):** the demo paper name → `My paper` in the 5 tracked places
  (`frontend/src/lib/server/fixtures.ts:334`, `frontend/src/lib/layout/types.ts:456`,
  `frontend/src/lib/layout/EditionPage.render.test.ts:30`, `frontend/src/routes/papers/edition.e2e.ts:25` and
  `:105`), the two unreferenced demo PNGs deleted. Listed-not-deleted: `backend/_beat_demo.py`,
  `frontend/src/lib/curated/fixtures/beat-demo.json`, `backend/tests/fixtures/plan_demo.json` +
  `plan_artpaper.json`. Untracked `harness-local/` left untouched (one archive mention of the old name stays
  for the manager).
- **Followups taken:**
  - `frontend/src/lib/layout/adapt.ts:38 DEFAULT_PAPER_NAME` "The Daily Tea" → "My paper" (the backend default
    `backend/app/core/papers.py:12`), so API-served editions no longer render an h1 equal to the toolbar
    wordmark; owning tests updated: `adapt.test.ts:65`, `edition.api.e2e.ts:21`.
  - `EditionPage.render.test.ts:30` scoped to the h1: `/<h1[^>]*>\s*My paper\s*<\/h1>/`.
  - `docs/third-party-assets.md:40`: dropped `docs/images/` (the two deleted PNGs were its only tracked files).
- **Followups left:** the three sample fixtures still set `"paperName": "The Daily Tea"` —
  `frontend/src/lib/server/fixtures/compact-brief-edition.json:3`,
  `frontend/src/lib/server/fixtures/looks-edition-no1.json:3`,
  `frontend/src/lib/server/fixtures/page-contract-edition-no1.json:3` (data-only; no test pins their paper
  name); the untracked archive mention.

## Rebase onto the floor

`lane/demo-name-removal` + pass 2 rebased onto `0aab0be8e`; only `STATE.md` conflicted (took the lane's version
at the first applied commit). New lane shas: `0b4dfa90b` fixtures, `f10584eb0` worklog+state, `c66203e8a`
elision, `e25a2a3d9` header clock, `8c8a9c666` §10 blocker fix, `a33d9c240` adapt default, `77040b555` h1
assertion, `69282e59f` docs assets; the census/doc re-derive commit follows.

## Verified at the pass-2 tip (BASE `0aab0be8e`)

- Red-first (adapt): `adapt.test.ts` expecting 'My paper' → 1 failed | 32 passed (33); after the constant, 33
  passed.
- `npx vitest` on `adapt.test.ts` + `EditionPage.render.test.ts`: 67 passed · `npm run check`: 0 errors,
  3 warnings (same as base).
- Playwright `edition.e2e.ts` + `edition.api.e2e.ts`: 35 passed (24 + 11) in 12.7 s.
- `make verify-changed BASE=0aab0be8e` green: 21 test files, vitest 232 passed, Playwright 35 passed, static
  12.6 s + tests 16.3 s = 32.9 s.
- `make check-sizes-changed BASE=0aab0be8e` exit 0, vacuous (SCOPES covers `.py`/`.svelte`; the diff has
  none).
- `make verify-static-delta BASE=0aab0be8e` PASS: new 0; format/pyrefly/sizes 0 introduced, 0 pre-existing,
  0 fixed.
- `make log-lint` exit 2 on pre-existing reds only; neither red list names `demo-name-removal.md`.
- `make tip-audit ARGS=--require-tip`: 65/66 · 1 red (`suite`: `evidence/suite_green.json` read at the floor
  sha; the lander runs `make land-suite`) · 0 of 4 walls STALE (wall inputs unmoved; no `walls-refresh` run).
