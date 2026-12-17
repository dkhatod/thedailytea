# Lane `page-plan-wire-1` — state

**Where.** Base `0ddc4e9c1` (`origin/land/final5`), worktree `/tmp/wt-ppw1`, branch `lane/page-plan-wire-1`.

**Done.** Reader wire (ADR-0196): projection `app/services/reader_plan.py`, migration `0043 edition_plan_wire` +
`app/repositories/plan_wire.py`, `edition_publish.write_edition` (stores plans + precompressed slices;
`edition_writer.py` re-export shim), routes `app/api/v1/edition_plan.py` (`/plan`, `/plan/wire`), SvelteKit route
streams stored gzip with Content-Encoding/ETag/304/immutable cache, reader reads `?page=1` then per page, fake-api
updated, openapi + generated client regenerated, ADR-0196 + composition/auth docs + schema catalog (with
`edition_plan_wire` in 3.4, new grouping test + harness data_edge, blind pin 18→17) + data-model verified dates.

**Measured (dev DB, gzip-9 mtime 0).** no1-60 (799d65e3): 954,783/92,251 → 563,982/31,622; first page 1,184 B; max
page 5,640 B. huge-263 (f7bbd432): 6,520,504/913,313 → 2,032,926/121,959; first page 2,251 B. Publish wire build:
18.5 ms for 20 pages (21 gzip-9 calls).

**Checks.** static-changed green (16 files); check_sizes 0 over budget/ceiling; static_delta --base 1084f1eaa PASS;
seam gate passed (4 checks); backend owning tests green; frontend vitest 173 files/1720 tests, svelte-check 0 errors.
verify-changed run 1: 1215 passed / 2 skipped / 7 failed — 3 ours (preview test updated for projected wire; census +
view walls were stale generated pins → rederive), 2 duckdb lock contention from another lane (environment), 2
source-plugin reds reproduced on base `0ddc4e9c1` worktree. Run 2 pending on final commit.

**Next command.** `uv run python scripts/rederive.py` (clean tree) → commit derived → final `make verify-changed
BASE=0ddc4e9c1` → `make tip-audit ARGS=--require-tip` → `make log-lint` → report.
