# Lane `page-plan-wire-1` — state

**Where.** Base `0ddc4e9c1` (`origin/land/final5`), worktree `/tmp/wt-ppw1`, branch `lane/page-plan-wire-1`.

**Done.** Projection/split/precompress wire (ADR-0196): `app/services/reader_plan.py`, migration `0043` +
`app/repositories/plan_wire.py`, `edition_publish.write_edition` (stores plans + wire; `edition_writer.py` is a
compatibility re-export), routes in `app/api/v1/edition_plan.py` (included by `editions.py`), SvelteKit plan route
streams stored gzip with Content-Encoding/ETag/304/immutable cache, reader state reads `?page=1` then each remaining
page, fake-api updated, openapi + client regenerated, ADR + docs + schema doc (with `edition_plan_wire` in 3.4) +
data-model/extension-seams/postgres-architecture verified dates updated.

**Measured (dev DB, gzip-9 mtime 0).** no1-60 (799d65e3): stored 954,783/92,251 → reader 563,982/31,622; first page
1,184 B; max page 5,640 B. huge-263 (f7bbd432): 6,520,504/913,313 → 2,032,926/121,959; first page 2,251 B. Publish
wire build: 18.5 ms for the 20-page plan (21 gzip-9 calls).

**Checks.** static-changed green (14 files); check_sizes 0 over budget/ceiling (gen_schema_doc 399/399);
static_delta --base 1084f1eaa PASS; seam gate passed (4 checks, api+schema); backend owning tests 42 passed earlier,
frontend vitest 173 files / 1720 tests, svelte-check 0 errors. Pending: verify-changed (running), rederive at final
commit, tip-audit --require-tip, log-lint, worklog, report.

**Next command.** `make verify-changed BASE=0ddc4e9c1`; then `uv run python scripts/rederive.py` at final commit;
`make tip-audit ARGS=--require-tip`; `make log-lint`.
