# Lane `page-plan-wire-1` — state

**Where.** Base `0ddc4e9c1` (`origin/land/final5`), worktree `/tmp/wt-ppw1`, branch `lane/page-plan-wire-1`.

**Done.** Reader-plan projection `backend/app/services/reader_plan.py` (pinned to `page-plan.ts` and the reader
components' reads; `page.refs`/`page.blocks` kept — read by `memory.ts`/`frameContinuity.ts`), per-page split and
first-page slice, migration `0043 edition_plan_wire` + `app/repositories/plan_wire.py`, gzip-9 + strong ETag stored at
publish in `app/services/edition_publish.py` (`edition_writer.py` is now a re-export shim), `/v1/editions/{id}/plan`
projected + 304 + immutable cache, `/plan/wire` raw gzip/identity hop, SvelteKit route streams stored bytes with
Content-Encoding/ETag/304/immutable cache, reader state reads `?page=1` then per page (frame switch reads whole plan),
fake-api updated, openapi + generated client regenerated, ADR-0196 + docs updated.

**Measured (dev DB, gzip-9 mtime 0).** no1-60 (799d65e3): stored 954,783/92,251 → reader 563,982/31,622; first page
1,184 B; max page 5,640 B. huge-263 (f7bbd432): 6,520,504/913,313 → 2,032,926/121,959; first page 2,251 B. Publish
wire build: 18.5 ms for the 20-page plan (21 gzip-9 calls).

**Checks so far.** `verify-static-changed BASE=0ddc4e9c1` green (13 files); `check_sizes --changed 0ddc4e9c1` 0 over
budget / 0 over ceiling; backend owning tests + `lint-imports` green; frontend `npx vitest run` 173 files / 1720
tests green; `npm run check` 0 errors.

**Next command.** Read `/tmp/ppw1/verify_changed.log` (background run), then `static_delta --base 1084f1eaa`, seam
`harness.py check --fail-on-seam --base 0ddc4e9c1`, `rederive` at final commit, `tip-audit --require-tip`,
`log-lint`, write `evidence/worklogs/lanes/page-plan-wire-1.md`, commit.

**Last thing that worked.** `uv run pytest tests/test_reader_plan.py tests/test_edition_plan_wire.py
tests/test_edition_plan_api.py tests/test_curated_page_plans_repo.py tests/test_plan_wire_repo.py
tests/test_migration_graph.py tests/test_openapi_artefact_is_fresh.py tests/test_openapi_edition_fields.py -q` → 42
passed; `npx vitest run` 1720 passed.
