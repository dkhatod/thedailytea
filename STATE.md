# Lane `open-edition-eval-1` — state

**Done on this branch.** The open-edition eval row measures the reader's real open:
- `harness/perf/journeys.toml`: `open_edition` is `source = browser_journey`, metric `first_sheet_ms`,
  mode `warm`, pin `open_edition_p50_ms`, target 1000; children `open_edition.ttfb` (target 200),
  `open_edition.lcp`, `open_edition.plan`, `open_edition.plan_bytes` (`unit = bytes`, pin
  `open_edition_plan_gzip_bytes`, target 45000), plus the real FastAPI `product_span` rows
  `/v1/editions/{edition_id}` and `/v1/editions/{edition_id}/plan` and the SvelteKit `web_span`
  row `/papers/[slug]/editions/[number]`. No row names `/cuts`.
- `frontend/src/hooks.server.ts` (+ `src/lib/server/webTelemetry.ts`): route template, method, ms,
  outcome and status appended to `TDT_TELEMETRY_DIR/web_spans.jsonl`; no content or URL params.
  `compose.yaml` web service mounts the same `performance-data` volume and dir.
- `scripts/probes/open_edition_probe.py`: Playwright probe (cold/warm/both; default warm, runs 10,
  warmup 1; JSON to the shared records data dir; refuses a missing plan request or non-200 open;
  reads SQL/API deltas from a private copy of `product_spans` because the live recorder holds the
  DuckDB write lock; git rev via `harness.core.proc.run`).
- `eval_sources.py` + `eval_readers.py` + `eval_render.py`: `browser_journey` and `web_span` sources,
  unit-aware rows (ms/bytes), a `bytes` pin map; `check_perf.py` + `check_perf_rules.py` gate bytes
  with the same tolerance, only-falls and raise door.
- Baseline measured on this tree (local adapter-node + API on disposable Postgres, 7-page curated
  edition, 8 items; `--kind both --runs 10`): `open_edition_p50_ms 120.0` (warm first-sheet p50;
  TTFB p50 33.8, LCP p50 114, plan p50 0.7 cached, DOM 938, 9 API calls / 22 SQL warm; cold first
  sheet 248.6, 10 calls / 24 SQL) and `bytes.open_edition_plan_gzip_bytes 13301` (224 355 B
  decoded; warm transfer 0 from memory cache, cold transfer 13 601 B). Raw samples in
  `harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json` (also copied
  to the source checkout's shared records data dir with eval-baseline.json and perf_baseline.json).
- Read-path targets reported as row `target`s / docs/harness/PERF.md: TTFB 200 ms, first sheet 1000 ms,
  plan first page 5 KB gzip (not yet a separate probe metric), 60-item frame 45000 B gzip. Read path
  itself untouched (`read-path-1` / `page-plan-wire-1`).

**Checks at the final tree.** `check-perf: green — 5 journeys, 1 byte pin, 8 family shares`;
`check-sizes` 0 over budget (33 named-debt over ceiling unchanged); `verify-static-changed BASE=ae7b5ffea`
green; `verify-changed BASE=ae7b5ffea` green (127.7 s; 14 python test files + frontend hook test);
seam check `--fail-on-seam --base ae7b5ffea` 0 seams; `rederive` green at this commit with 0 of 4 walls
stale (sabotage 51/51, parameter-proofs 17/17, scenarios 49, parity 76 passed); `tip-audit --require-tip`
73/74 (the one red is the lander's suite receipt at an older sha) · `log-lint` open-edition worklog clean
(40 pre-existing red worklogs remain). No merge, no push, no OptMem.
