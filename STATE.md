# Lane `page-plan-wire-1` — state

**Where.** Base `0ddc4e9c1` (`origin/land/final5`), worktree `/tmp/wt-ppw1`, branch `lane/page-plan-wire-1`.

**Done (wip).** Reader-plan projection `backend/app/services/reader_plan.py` (48 primitive fields, page/plan
fields pinned to `page-plan.ts` and component reads; `page.refs`/`page.blocks` kept — both read by the reader),
per-page split + first-page slice, migration `0043 edition_plan_wire` (gzip-9 + strong ETag stored at publish in
`edition_writer`), `/plan` projected + 304 + immutable cache, `/plan/wire` raw gzip/identity hop for the SvelteKit
route, SvelteKit route streams stored bytes, reader state loads `?page=1` then per page; fake-api updated; openapi +
generated client regenerated; ADR-0196 + docs updated; rederive ran.

**Measured (dev DB, gzip-9, mtime 0).** no1-60 (799d65e3): stored 954,783/92,251 → reader 563,982/31,622; first
page slice 1,184 B; max page 5,640 B. huge-263 (f7bbd432): 6,520,504/913,313 → 2,032,926/121,959; first page 2,251 B.

**Next command.** Run checks: static on changed files, check_sizes --changed 0ddc4e9c1, static_delta, frontend
`npm run check`, slow tests against `/tmp/ppw1/testdb_url.txt` (disposable Postgres on 5432), then commit; rederive
at final commit; tip-audit --require-tip; log-lint; worklog.

**Last thing that worked.** Fast + slow suite for the wire: `TEST_DATABASE_URL=$(cat /tmp/ppw1/testdb_url.txt) uv run
pytest tests/test_edition_plan_wire.py tests/test_edition_plan_api.py tests/test_curated_page_plans_repo.py -q` → 27
passed; `npx vitest run src/lib/reader src/lib/curated src/routes/api/editions` → 49 files / 445 tests passed.
