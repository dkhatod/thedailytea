# compose-prefix-cache-1-pass3 — work log

**Wall clock:** ~2026-12-17T17:00:00-05:00 → 2026-12-17T18:45:00-05:00   **Commands:** ~35   **Guarded seconds:** ~900
**Tip at start:** `d8cd7f7ce` (lane/compose-prefix-cache-1-pass2)   **Tip at end:** see `git log -1`   **Files touched:** two stale-seam tests, `test_curated_budget.py` per-guard coverage, `rederive_docs.py` + test, `test_land_train_derived_docs.py` dynamic pin, merged final5 conflicts (`docs/decisions.md`, `pyproject.toml` union), rederived docs/pins/report/stamps.

## LOG

```jsonl
{"t": "2026-12-17T17:00:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T17:03:00-05:00", "stamp": "observed", "cmd": "git fetch; git coworktree add -b lane/compose-prefix-cache-1-pass3 /tmp/wt-cpc1p3 lane/compose-prefix-cache-1-pass2", "exit": 0}
{"t": "2026-12-17T17:05:00-05:00", "stamp": "observed", "cmd": "uv run pytest -q backend/tests/test_curated_fill_ladder.py::test_the_ladder_runs_on_the_settled_paper_and_fills_it backend/tests/test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost", "exit": 1, "why": "reproduced both reds at d8cd7f7ce: 2 failed (ladder never measured; floor wins the trade)"}
{"t": "2026-12-17T17:12:00-05:00", "stamp": "observed", "cmd": "fix stale seams: patch fill_ladder._fill_openings (bound by value) and search.templates_for (arrange_compat delegates there)", "exit": 0, "why": "red->green: 2 passed in 0.12 s; tests unchanged since 34d5c55b4, both splits are the stale seam, no behaviour change"}
{"t": "2026-12-17T17:15:00-05:00", "stamp": "observed", "cmd": "git merge origin/land/final5 (ab6df69e9)", "exit": 0, "why": "12 conflicts exactly as review; derived/docs/state to final5; docs/decisions.md unioned (telemetry + ADR-0196); pyproject unioned (final5 curated contracts + telemetry contract + named fanout->config exception)"}
{"t": "2026-12-17T17:20:00-05:00", "stamp": "observed", "cmd": "uv run lint-imports", "exit": 0, "why": "15 kept, 0 broken (first run 3 broken via fanout -> app.config; named ignore added and Provisional decision recorded)"}
{"t": "2026-12-17T17:25:00-05:00", "stamp": "observed", "cmd": "uv run pytest -q backend/tests/test_curated_budget.py scripts/tests/test_rederive_docs.py", "exit": 0, "why": "19 passed after 8 new per-guard tests and rederive_docs flag consistency"}
{"t": "2026-12-17T17:35:00-05:00", "stamp": "observed", "cmd": "mutate each of 10 should_stop guards to False one at a time; run test_curated_budget.py", "exit": 1, "why": "each guard has its own red mutation: arrange 259, compose_settle 103/251, fill_ladder 50, search 101/134/193/246/339, settle_ends 147"}
{"t": "2026-12-17T17:45:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (dirty; then clean cycles)", "exit": 0, "why": "docs/concepts/census 96/EXPECTED 182/reachable 322/quotes/view/report; stamps refreshed at final commit"}
{"t": "2026-12-17T17:55:00-05:00", "stamp": "observed", "cmd": "uv run pytest -q <12 owning files>", "exit": 1, "why": "92 passed, 1 xfailed, 1 failed: test_land_train_derived_docs hardcoded census view budget 19777 vs rederived 19791; base pin from ab6df69e9"}
{"t": "2026-12-17T18:05:00-05:00", "stamp": "observed", "cmd": "make check-sizes-changed BASE=0ddc4e9c1; make verify-static-delta BASE=0ddc4e9c1; harness.py check --fail-on-seam --base 0ddc4e9c1", "exit": 0, "why": "sizes 152 changed 0 over budget 2 named-debt ceilings; static delta PASS after typing guard dummies Any/no new type-ignore; seam gate passed (4 checks)"}
{"t": "2026-12-17T18:15:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/parameter_proofs.py", "exit": 0, "why": "17/17 proved, 0 red after two size-budget trims and parity type-ignore fix"}
{"t": "2026-12-17T18:20:00-05:00", "stamp": "observed", "cmd": "uv run pytest -q scripts/tests/test_land_train_derived_docs.py::test_the_real_train_resolves_the_three_docs_and_the_train_tree_passes_the_checks", "exit": 0, "why": "dynamic budget pin; STATE/worklog mention tip-audit keeps census docs count stable in the train fixture"}
{"t": "2026-12-17T18:30:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (FINAL commit); make tip-audit ARGS=--require-tip; make log-lint", "exit": 0, "why": "final pins and receipts; see Checks"}
```

## Two red tests: stale test seams, not behaviour regressions

- **`test_curated_fill_ladder.py::test_the_ladder_runs_on_the_settled_paper_and_fills_it`** — red at
  `d8cd7f7ce` with `the ladder never measured a paper`. The source split `fill_ladder` out of
  `settle_ends` and imports `_fill_openings` by value (`from .settle_ends import ... _fill_openings`);
  the test still patched `settle_ends._fill_openings`, so the patch never intercepted the call.
  Both test files are byte-identical to `34d5c55b4` where they passed; production behaviour is
  unchanged. **Fix: patch `fill_ladder._fill_openings`** (one line, inline comment; file stays at
  its 228-line budget). Red `2 failed` → green `2 passed in 0.12 s`.
- **`test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`** — red
  with `the floor wins the trade the old rank refused`. The split moved `_search_crowned` into
  `arrange_compat`, whose `templates_for` delegates to `search.templates_for`; the test patched
  `arrange.templates_for` (a re-export alias), so `_search_crowned` saw the real empty template
  family, found no searchable desk and returned the incumbent. Production callers
  (`arrange.walked`) call `search.crowns` directly with `templates_for(seed)`; no behaviour
  regression. **Fix: patch the owning name `search.templates_for`** (file stays at its 358-line
  budget). Both green together: `2 passed`.

## Followups

1. **Per-guard budget coverage.** Added 8 direct guard tests in `test_curated_budget.py`
   (`arrangements`, `templates`, `crowns`, `crown_one_page`, `best_at`, `_section_ends`,
   `settle_winner` pass loop and drift loop) plus fixed the forced-budget stage assertion to
   `{"walk", "settle"} <= stages`. **Mutation proof:** mutating each of the 10 `should_stop`
   call sites to `False` one at a time reds `test_curated_budget.py` (including arrange 259,
   compose_settle 103/251, fill_ladder 50, search 101/134/193/246/339, settle_ends 147). The
   arrange/fill guards are covered by the existing forced-budget and R10 tests.
2. **`pyproject.toml` trial-merge union.** Resolved to final5's curated contract set
   (`The curated engine imports no app layer`, `The curated editor imports facts and contracts
   only`, etc.) + `Product code never imports telemetry`. The lane's `app.curated.fanout` reads
   `Settings.compose_workers` lazily; `lint-imports` reddened 3 curated contracts on
   `app.curated.fanout -> app.config`, so that single edge is named in the three contracts'
   `ignore_imports` (same pattern as the three `app.core` edges) and recorded **Provisional** in
   `docs/decisions.md`. `lint-imports`: **15 kept, 0 broken**; `test_architecture.py` and
   `test_curated_naming.py::test_the_curated_contracts_are_named_in_pyproject` pass.
3. **`rederive_docs` dirty-tree concepts mismatch.** Fixed cheaply: `_step`'s `flags` (renamed
   from `verify`) now reach `--check`, `--write` and the post-write `--check` alike, so
   `concepts.py --worktree` measures the same tree source in the writer and both checks; test
   updated and fake-writer state machine adjusted. `scripts/tests/test_rederive_docs.py` green.

## Checks at the final tree

- Owning tests: 12 files (budget, fill ladder, crown, fanout, flow memo, compose settle, settle
  cost, curated naming, architecture, rederive_docs, land_train_derived_docs, script CLI imports)
  — **93 passed, 1 xfailed in 180.72 s**; the two named tests alone: **2 passed in 0.16 s**.
- `make check-sizes-changed BASE=0ddc4e9c1`: 152 changed files, **0 over budget**, 2 over ceiling
  named debt (`harness/tests/test_visibility_lake.py`, `scripts/explain_gates.py`).
- `make verify-static-delta BASE=0ddc4e9c1`: **PASS** (0 introduced ruff/format/pyrefly/sizes).
- `uv run harness/bin/harness.py check --fail-on-seam --base 0ddc4e9c1`: exit 0, 4 seam checks
  (composition, curated, schema).
- `rederive.py` at the FINAL commit: pins match; census 96, EXPECTED 182, reachable 322; 0 of 4
  walls stale (sabotage 47/47, parameter-proofs 17/17, scenarios 49, parity 76 — all green at
  `40c5ff0d9`); report page green.
- `tip-audit --require-tip`: **69/70**, only red = `suite green at this tree` (the lander's
  suite receipt, read at b0e73c4a51e7; the lane never runs land-suite / verify-fast / verify-full).
- `log-lint`: pass3 log **green**; 20 pre-existing tracked reds unchanged.
- `verify-changed BASE=0ddc4e9c1`: **not re-run** — pass2's run hit the 600 s pytest cap (exit 124
  at 2154/7311, 0 failing) and the shared KIT_GUARD capacity was held; owning selection + static
  delta stand in per the brief.
- No merge, no push.

## Dead ends and notes for the next lane

- **Waited on nothing, but the base moved:** `origin/land/final5` advanced from `ab6df69e9` to
  `682f0295c` (222 commits) while this lane worked; the merge is against the fetched tip
  `ab6df69e9` as the brief named. The lander's re-review/merge will baseline on the newer tip.
- **Two size budgets bit by 2 lines each:** adding a 2-line comment to the two red-test fixes
  pushed `test_curated_fill_ladder.py` (230/228) and `test_curated_crown.py` (360/358) over
  budget; the comment moved inline to keep both at their recorded budgets without raising ceilings.
- **`STATE.md` content affects the census consumer count:** `tip-audit` consumer matching greps
  tracked `.md` files; a train floor whose `STATE.md` lacks the word changes the regenerated
  census and reds `test_projection_census.py` inside the land-train fixture. This lane's final
  STATE/worklog name `tip-audit`, which is why the train integration test passes.
- **Next three lines:** (1) when merging onto newer final5, expect null conflicts on derived
  docs/pins — rederive after the merge; (2) fanout's `app.config` ignore is Provisional — moving
  the width read into `app/services/curated_compose.py` retires it; (3) keep test-side patches on
  the module that looks up the name (`fill_ladder`, `search`), not its re-export facade.

## §10 Tools I did not use

- `make find` — not_used: brief, review JSON and pass2 worklog named every file.
- `make explain` — not_used: no gate explanation needed; sizes/static/seam read directly.
- `make cost` — not_used: tests under 2 minutes; verify-changed owned by land.
- `make verdict` — not_used: brief named the checks; reds reproduced directly.
- `make lanes` — not_used: single lane worktree; no shared ledger claims.
