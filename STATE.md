# STATE — lane/demo-sample-removal

**Base:** `origin/land/final5` = `8c4d8e04f` · **Worktree:** `/tmp/wt-dsr` · **Branch:** `lane/demo-sample-removal`.

## What changed

- Deleted the three sample papers (`DEMO`, `QUIET`, `LIMITED`) from `frontend/src/lib/server/fixtures.ts`
  and the server branch + flag that served fixtures from `editions.ts`, the three Playwright configs and
  `Makefile`; deleted the sample-mode `editions.test.ts` cases.
- The remaining render fixtures (`placed`, `contract`, `columns`, `wideline`, `compact`, `looks`) are now
  served by `tests/fake-api.mjs` at their slugs (Node runs the TS fixture module; an Edition→DTO adapter
  restates `adapt.ts` in reverse), so the browser specs and notebook suite keep running.
- `edition.e2e.ts` repointed to the API fixture paper's second edition (19 cases; 5 demo-only cases deleted).
- Deleted `backend/_beat_demo.py`, `frontend/src/lib/curated/fixtures/beat-demo.json` and the `check_sizes`
  EXEMPT row; deleted `backend/tests/fixtures/plan_demo.json` + `plan_artpaper.json` (0 tracked refs, not the
  artefact ADR-0127 cites — reported).
- Vitest render tests (`EditionPage`, `brief-rail`, `reader.render`) re-pointed off `DEMO`/`QUIET`/`LIMITED`
  to `PLACED` or a local synthetic edition.

## Next command

Verify the fixture-slug browser specs, then `make verify-changed BASE=8c4d8e04f`, `check_sizes --changed`,
`static_delta`, `rederive`, `tip-audit --require-tip`.
