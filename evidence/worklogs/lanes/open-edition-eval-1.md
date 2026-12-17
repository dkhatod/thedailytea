# open-edition-eval-1 — work log

## LOG

```jsonl
{"t": "2026-12-17T15:45:00+00:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T15:45:05+00:00", "stamp": "observed", "cmd": "git coworktree add -b lane/open-edition-eval-1 /tmp/wt-oee1 origin/land/final5; git merge 8b6c9c157", "exit": 0, "why": "merged eval-loop-1 from land/final5 0ddc4e9c1; 16 conflicts resolved then re-derived"}
{"t": "2026-12-17T16:06:00+00:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_eval.py scripts/tests/test_check_perf.py scripts/tests/test_open_edition_probe.py -q; npx vitest run src/hooks.server.test.ts", "exit": 0, "why": "red-first tests green: 43 python + 4 hook"}
{"t": "2026-12-17T16:08:00+00:00", "stamp": "observed", "cmd": "uv run python scripts/probes/open_edition_probe.py --base-url http://127.0.0.1:3011 --route /papers/db9f32db-2d0b-4b7d-828a-fb9ce5ea0135/editions/1 --cookie tdt_session=*** --kind both --runs 10 --perf-dir /tmp/oee1-telemetry", "exit": 0, "why": "20 samples (10 warm + 10 cold) on a disposable Postgres stack with a 7-page curated edition, 8 items"}
{"t": "2026-12-17T16:10:00+00:00", "stamp": "observed", "cmd": "uv run python scripts/probes/eval.py --bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf --record; uv run python scripts/check_perf.py --write", "exit": 0, "why": "recorded eval.json and pinned open_edition_p50_ms 120.0 + bytes.open_edition_plan_gzip_bytes 13301; check_perf green"}
{"t": "2026-12-17T16:25:00+00:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census, concepts, projection quotes, EXPECTED 180, reachable 323; report regenerated; stamps skipped until clean fix"}
{"t": "2026-12-17T16:26:00+00:00", "stamp": "observed", "cmd": "cd frontend && npm run check", "exit": 0, "why": "svelte-check 0 errors / 3 pre-existing warnings"}
```

**Wall clock:** ~15:45 → 16:40 UTC   **Commands:** 6 recorded + final checks
**Tip at start:** `0ddc4e9c1` (origin/land/final5, merged `8b6c9c157`)   **Tip at end:** rederive commit

## 1. Where I started, and why there

Read the brief whole, `docs/harness/HEAD.md`, the scout study §7.3 and §4.7/§4.8, the eval-loop files
(`eval.py`, `eval_sources.py`, `journeys.toml`, `check_perf.py`, `perf_baseline.json`, `PERF.md`),
backend `http_telemetry.py` / `telemetry.py` / `telemetry_kinds.py`, and the frontend edition route and
existing read-path-1 probe.mjs. The merge of `8b6c9c157` conflicted in 16 files: I kept HEAD's template
prune in `arrange.py` while keeping eval-loop's stage timers, took eval-loop's `census_classes` views
split plus HEAD's `land_train` row, kept HEAD's newer `HOWTO-tooling` rederive section and appended
eval-loop's eval section, and re-derived every pin.

## 2. The recon that paid, and the recon that did not

Paid: reading the study's exact measurement spec; inspecting the existing `read-path-1/probe.mjs` for the
first-sheet selector and LCP/Resource Timing fields; reading `telemetry.py` to learn that a live
recorder holds the DuckDB write lock; reading `eval_sources.share_and_status` to see where a bytes unit
would break; finding `/tmp/ev1-capture/perf` still held the worker spans so `eval --record` could keep
the existing grab/warm-build/cold-first baseline rows. Did not pay: looking for `timeout` (absent on
this machine), scanning for an existing local-stack seed script (none; wrote a throwaway seeder with the
backend test fixtures), and re-reading `harness-local/performance` (empty in this worktree).

## 3. Decisions, and what decided them

- `open_edition` journey wall is `first_sheet_ms` (the reader's wait) and TTFB is its child; the old
  `/cuts` row is deleted, not repaired (`/cuts` is the left-out list and never called on open).
- Bytes live in their own baseline/snapshot map with a unit field, not in the ms journeys map; the
  scorecard and ladder format each unit and show the target column/line.
- The SvelteKit hook writes JSONL beside the API's DuckDB segments (`TDT_TELEMETRY_DIR`), because the
  web image has no DuckDB client; route template from `event.route.id`, unmatched → `/{unmatched}`.
- The probe copies `*.duckdb` + WAL into a private temp dir before reading `product_spans`, since the
  live API owns the write lock; SQL is null with a reason when no product_spans table exists.
- Baseline fixture is one curated 7-page edition (8 items) on a disposable local Postgres; the 60-item
  plan-byte target is reported, not claimed met.

## 4. Dead ends, with their price

- First probe run with `--kind both` wrote 10 samples instead of 20 (the warm branch had `range(0)` for
  both); fixed and re-ran (+20 s).
- `eval --record` on only the new telemetry dir lost grab/warm-build/cold-first (check_perf NOT
  MEASURED); recovered by combining `/tmp/ev1-capture/perf` with the new segment (+2 min, no data lost).
- `rederive` invoked the stamp refresh which ran wall commands beyond the 120 s tool wait; killed once
  (+2 min) and deferred to the final clean commit.
- Module budgets: `eval.py`, `check_perf.py`, `eval_sources.py`, the two large test files and
  `census_classes.py` grew; split by responsibility into `eval_render.py`, `eval_readers.py`,
  `check_perf_rules.py`, `census_classes_different.py` and sibling test modules, then `--write`.

## 5. What I could not find

- No first-page-only plan byte metric exists yet (that is `page-plan-wire-1`); the probe records the
  whole frame request's transfer/decoded/gzip bytes.
- No frozen 60-item edition fixture in the tree; the baseline is a 7-page / 8-item curated edition.
- No existing local-stack seeding command in the repo; the disposable Postgres seeder was a temp file.

## 6. Where I waited

- `rederive` stamp refresh (wall commands) — ran past the tool wait once; final run after commit.
- `scripts/tests/test_land_train_derived_docs.py` real-train test took ~44 s (it copies the tree).

## 7. What I would delete, and what I would keep

Delete the `/cuts` row and the duplicated "Five pins" prose from eval-loop's branch (already superseded
by HEAD's rederive section). Keep the read-path probe's init-script shape, the private-copy DuckDB read,
and the `bytes` pin map — all three made an honest measurement possible without touching the read path.

## 8. What I would tell the next lane, in three lines

Run `scripts/probes/open_edition_probe.py` against a production adapter-node build + telemetry-on API
(disposable Postgres; the fake API gives bytes but SQL null). `--journey-json` overrides the shared
records sample path. The 60-item frame and first-page gzip targets still need a 60-item fixture and the
first-page slice; 10x work is in `read-path-1` / `page-plan-wire-1`, not here.

## 9. Checks

- Red-first: probe tests (5), open-edition/browser_journey/bytes eval tests, check_perf bytes tests (4),
  hook span test (4) failed before implementation and passed after (`43 passed` python, `4 passed` vitest).
- `make verify-static-changed BASE=ae7b5ffea`: green (19 static tests; 18 changed python files 0 over budget).
- `make verify-changed BASE=ae7b5ffea` at the final tree: green, 127.7 s (14 python test files + frontend
  `hooks.server.test.ts`); 115 passed, 1 skipped, 1 observer unknown on the first run (census stale before
  the re-derive) → green after.
- `check-sizes`: full 0 over budget, 33 named-debt over ceiling unchanged; `--changed ae7b5ffea`: 18 files,
  0 over budget. `check-perf`: green — 5 journeys, 1 byte pin, 8 family shares.
- Seam: `harness.py check --fail-on-seam --base ae7b5ffea` → no seam touches.
- `rederive` at the final clean commit: all pins green, `walls-refresh 0 of 4` stale; sabotage 51/51,
  parameter-proofs 17/17, scenarios 49, parity 76 passed. `tip-audit --require-tip`: 73/74 (1 red = the
  lander's suite receipt at f23be2b0534a). `log-lint`: this worklog clean; 40 pre-existing red logs remain.
- Not run by rule: `land-suite`, `verify-fast`, `verify-full`, merge, push.

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named the files and the study gave the spec; direct reads first.
- `make explain` — not_used: the gate is new and its refusal table was read from check_perf.py.
- `make cost` — not_used: probe runs were 20 opens (~2 s each) under a tool wait; no unbounded run.
- `make verdict` — not_used: the only reds were derived pins and budgets, re-derived and written here.
- `make lanes` — not_used: own worktree from a stacked merge; no shared-file edit.

No `verify-fast` / `verify-full` / `land-suite` in a lane (brief and standard forbid them). No merge,
no push. No OptMem.

