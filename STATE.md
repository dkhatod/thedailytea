# STATE — lane/perf-loop-b-bench-followups

Branch `lane/perf-loop-b-bench-followups`, worktree `/tmp/wt-plbf`.
Base: `lane/perf-loop-b-bench-pass3` = `24ddfbb1d` (NOT in `origin/land/final5`; checked with
`git merge-base --is-ancestor`, exit 1). Stack: `lane/perf-loop-a-stages-pass2` merged at
`8599b992f` (its eight `compose.<family>` stages; conflicts derived-only).

## Done (the five owner-agreed followups)
1. **The record is the machine + shares** (`0c5546c05`): `harness/perf/bench.json` is
   `schema: tdt.bench.v2` — `profile` (capacity profile name), resolved `workers` (the `auto` knob
   capped by the rung), `cores`, `families.<stage>.{measured, n, median_ms, share_pct}` where
   `share_pct = 100 × family median / compose median` (one decimal, the `compose-families`
   report's arithmetic), and **no** clock-derived field (`wall_s` lives in the per-run JSON).
   `validate_record` refuses a record missing `profile`, `workers`, `n` or `pool_sha`.
2. **Pool hygiene**: `compose_bench_pool.USER_SELECT` reads `users` identity columns only and the
   pool emits a placeholder name/digest (`tdt_bench_pool`, `!`) — no dev credential in `pool.sql`.
   The pool was frozen fresh (none existed on this machine); new `pool_sha 3227f638…`.
3. **Two post-fix repeats at `c0add774f`**: p50 **55 227 ms** (baseline, recorded) vs **48 157 ms**
   (repeat-2) → **+14.7 %** spread at load1 ~19 on 18 cores; family shares within **2.2 points**.
4. **Design deviations** in the probe docstring + `docs/composition-engine-operating.md`:
   pinned clock ⇒ `redate_sql` is a no-op; `next_compose_at` parked +3650 days; `rows` /
   `normalized_bytes` are the last issue's.
5. **Merge-only reds fixed forward**: `TELEMETRY_DIR_ENV = "TDT_TELEMETRY_DIR"` (`c0add774f` — A's
   strict `TDT_` guard made every bench refuse `NOT MEASURED`); `explain_provenance.py` 700 → 699
   (A's whole-tree `--write` recorded 699 for a file A never touched; `--write` refuses a raise);
   four static findings (S105/S608/pyrefly LiteralString/unused noqa); the projection doc
   re-derived to the merged census (52 rows).

## Last thing that worked
`make verify-changed BASE=8599b992f` green (238 passed, 1 skipped, 0 failed); `static_delta
--base 24ddfbb1d` PASS; `check_sizes --changed 24ddfbb1d` 0 over budget; seam gate exit 0;
`make tip-audit ARGS=--require-tip` 65/66 with 0 of 4 walls STALE (sole red the lander's suite
receipt); `rederive.py` green at the final commit.

## Next command
None — the lane is done; no merge, no push. C's pin reads `harness/perf/bench.json` and the two
repeat JSONs' spread as its tolerance basis.

## Open question for the owner
`page_plan` per-issue digests differed in 2 of 5 issues between the two repeats at equal
`normalized_bytes`, while `edition_items` digests matched 5/5. C must gate on `compose_p50_ms`
and `share_pct`, never on the plan digest. Also: the raise door the C brief assumes
(`scripts/size_budget_reasons.json`) does not exist — two legal lanes merged into an illegal
budget and the only legal fix was shaving one line from a docstring.
