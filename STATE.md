# Lane `page-plan-wire-1` — state

**Where.** Base `0ddc4e9c1` (`origin/land/final5`), worktree `/tmp/wt-ppw1`, branch `lane/page-plan-wire-1`.

**Done.** Reader wire (ADR-0196): `app/services/reader_plan.py` projection + per-page split + gzip-9/ETag,
migration `0043 edition_plan_wire` + `app/repositories/plan_wire.py`, `edition_publish.write_edition` stores plans +
precompressed slices (`edition_writer.py` re-export shim), routes `app/api/v1/edition_plan.py` (`/plan`,
`/plan/wire`), SvelteKit route streams stored gzip with Content-Encoding/ETag/304/immutable cache, reader state reads
`?page=1` then each page, fake-api updated, openapi + client regenerated, ADR-0196 + docs + schema catalog (with
`edition_plan_wire` in 3.4, new grouping test, harness data_edge, blind pin 18→17, sabotage anchor 17), worklog.

**Measured (dev DB, gzip-9 mtime 0).** no1-60 (799d65e3): 954,783/92,251 → 563,982/31,622; first page 1,184 B; max
page 5,640 B. huge-263 (f7bbd432): 6,520,504/913,313 → 2,032,926/121,959; first page 2,251 B. Publish wire build
18.5 ms for 20 pages.

**Checks.** static-changed green (16 files); check_sizes 0 over budget/ceiling; static_delta --base 1084f1eaa PASS;
seam gate passed (4 checks); backend owning tests + frontend 173 files/1720 tests + svelte-check 0 errors;
rederive clean at 40d5e3934 (sabotage 47/47, scenarios, parity 76, parameter-proofs 17/17 green); tip-audit
--require-tip 69/70 (0/4 walls stale; red = lander's suite_green.json receipt); log-lint lane green (36 pre-existing
reds elsewhere); verify-changed runs 1 and 3 reported only pre-existing source-plugin reds after our fixes; final
run at this commit in the report.

**Next command for the lander:** review and merge `lane/page-plan-wire-1`; run `make land-suite` at the landed tip
to refresh the suite receipt.
