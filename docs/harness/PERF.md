# PERF — the visible evaluation loop (measure → top row → one lever → measure → gate)

**TL;DR:** `make eval` prints a scorecard (journeys × stages), a bottleneck leaderboard and a
10x ladder for the reader's wait; rows live in `harness/perf/journeys.toml` and `make check-perf`
gates journeys, family shares and byte rows against `scripts/perf_baseline.json` (exit 2 is NOT
MEASURED or NOT COMPARABLE, never a silent pass; a raise needs an unexpired reason row).

One command, `make eval`, answers *where does the reader's wait go, and how far are we from 10x?*
It prints a scorecard (journeys × stages), a bottleneck leaderboard (ranked per unit, worst first,
share printed only under a parent), and the 10x ladder (baseline → 2x → 5x → 10x, ticked at the
current reading). Rows live in data
(`harness/perf/journeys.toml`); the readers live in `scripts/probes/eval_sources.py`, the CLI in
`scripts/probes/eval.py` (probe, beside `scripts/probes/engine_ab.py`), and the gate in
`scripts/check_perf.py` (`make check-perf`, inside `make verify-static`).

## The journeys and where each is measured

| journey | read path (code) | measured from |
|---|---|---|
| **warm-build** | `backend/app/worker.py::_run_compose` — refresh (skipped when fresh) + pool load/selection + `ComposeService.compose` + persist; `work_tick` claim → `jobs` row | the `job` span of a non-first-edition compose job (`make eval` reads the telemetry dir; default `harness-local/performance`) |
| **compose** | `ComposeService.compose` → `curated_compose.run` → `compose_plans`; 8 nested family phases (`app.compose_families`) | `scripts/probes/compose_bench.py` (`make bench`): 1 warm-up + 5 issues on a frozen re-dated pool, throwaway DB, `compose.p50` + `compose.<family>` shares |
| **grab** | `backend/app/worker_refresh.py::_refresh` → `services/refresh.py::refresh_profile_sources` (16 sources; `source`/`fetch`/`store` spans) | the `refresh` span and per-source spans in the telemetry dir |
| **cold-first / pioneer** | onboarding compose: `payload.first_edition=true` → refresh with `FIRST_EDITION_DEADLINE_S = 300` + `pay_owed_for_paper` (`pictures`) + compose + persist | the `job` span of a job carrying a `pictures` span; **not run by default `make eval`** — it needs an empty pool and an onboarding compose, so the row prints NOT MEASURED with that reason when the telemetry dir has none |
| **open-edition** | reader opens an existing edition: `GET /papers/[slug]/editions/[number]` (SvelteKit SSR; `frontend/src/hooks.server.ts` writes the `web_spans.jsonl` route-template span) → `/v1/editions/{edition_id}`, `/v1/editions/{edition_id}/plan` (FastAPI) → first sheet painted | `scripts/probes/open_edition_probe.py` (Playwright) JSON samples in `harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json`; child rows read `product_spans` for the real detail/plan routes, `web_spans.jsonl` for the SvelteKit route template, and the probe's `plan_gzip_bytes` (`bytes` map pin); `open_edition_p50_ms` is the warm first-sheet wall |

## The loop and the commands

```
make eval                       # bench (1 warm-up + 5 issues, ~4-5 min) + span reads + scorecard
make eval ARGS=--fast           # 1 warm-up + 1 issue (~1.5-2 min) for the inner loop; cannot --record
make eval ARGS=--json           # raw samples first (samples_ms, median_ci95_ms, outliers_ms); table derived
make eval ARGS=--record         # write harness/perf/eval.json (the measured snapshot)
make check-perf ARGS=--write    # record lower values into scripts/perf_baseline.json (only-falls)
make check-perf                 # the gate (verify-static runs it; JSON vs JSON, ~0.05 s)
```

## Measuring the browser open (`scripts/probes/open_edition_probe.py`)

The open-edition row is the one wait the API and worker spans cannot see: the browser→SvelteKit
SSR wall and the first sheet painted. `scripts/probes/open_edition_probe.py` opens one edition in
Chromium against a local stack (a production adapter-node build + API, or the fake API) and writes
JSON samples to the shared records data dir. It records TTFB (`responseStart`), the first-sheet mark
(the first `.curated-page[data-page="1"]` visible, fonts ready or a 1 s bound, two frames), LCP, the
plan resource's ms and transfer/decoded/gzip bytes, DOM nodes, and the API calls/SQL statements the
backend's `product_spans` recorded during each load (null with the reason on a fake API — never 0).
It refuses a missing plan request or a non-200 open. Manual command:

    uv run python scripts/probes/open_edition_probe.py \
      --base-url http://127.0.0.1:3000 \
      --route /papers/<profile-id>/editions/<number> \
      --cookie tdt_session=<session> --kind both --runs 10 \
      --perf-dir harness-local/performance

`make eval` reads `--journey-json` (default the shared records path above). Re-recording the
browser rows needs that shared records file present: it lives under gitignored `harness-local/`, so
a fresh checkout has none and records them NOT MEASURED n=0; pass the path explicitly, e.g.
`--journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json`.
The default is a warm open (`--kind warm`); `--kind cold` and `--kind both` add cold opens (fresh
browser context) beside the warm reloads. `frontend/src/hooks.server.ts` writes one
`web_spans.jsonl` line per request (route template, method, ms, outcome, status; never content or
URL parameters) into
`TDT_TELEMETRY_DIR` (default `harness-local/performance`; the web container mounts the same
`performance-data` volume in `compose.yaml`).

1. `make eval` (or `--fast` while iterating) → read the leaderboard's top row.
2. Try **one lever** on the composer/grab/picture path; keep the paper identical (`make engine-ab
   ARGS="--expect identical"` where applicable).
3. `make eval ARGS=--record` (or `make bench ARGS="--record"` then `make eval ARGS=--record`).
   Compare the row's p50 **and** the page-side equality (`edition_items.sha256`, normalized
   `page_plan` bytes) — findings diffs are named, not hidden.
4. Lower the pin: `make check-perf ARGS=--write`. `make check-perf` and `make verify-static` green.

### The gate and the raise door

`scripts/check_perf.py` reads `harness/perf/eval.json` (measured) vs `scripts/perf_baseline.json`
(pin). Exit **0** green; **1** red; **2** NOT MEASURED / NOT COMPARABLE.

- **NOT COMPARABLE** (exit 2): `pool_sha` differs from the pin, or the machine `profile` differs —
  the tolerance is calibrated per profile. A re-frozen pool is a new baseline, never a green
  comparison.
- **NOT MEASURED** (exit 2): no snapshot, missing/partial `bench` section, `n < 5`, or a gated family
  with `measured: false` — never read as 0, never a silent pass.
- **Red** (exit 1): a family `share_pct` above its pinned share (load-robust; no band), a journey
  p50 above `pin x tolerance`, or a malformed/expired row in `scripts/perf_raise_reasons.json`.
- **Red (bytes)**: a pinned byte row (`bytes.open_edition_plan_gzip_bytes`) above its pin x
  tolerance reds naming the byte counts and the limit, exactly like a journey p50.
- **Raise door**: `--write` records lower values only. A raise (or a new pool) needs an unexpired
  row `{"<metric>": {"reason": ..., "owner": ..., "expiry": "YYYY-MM-DD"}}` in
  `scripts/perf_raise_reasons.json`; an expired row is red and `--write` refuses. Metric keys are
  the pin keys (`compose_p50_ms`, `warm_build_p50_ms`, `grab_p50_ms`, `cold_first_p50_ms`,
  `open_edition_p50_ms`, `open_edition_plan_gzip_bytes`, `compose.templates`, …, plus `pool_sha`).

### The pin (initial baseline at the joined stack tip, 17 Dec)

`scripts/perf_baseline.json` (same values in `harness/perf/eval.json`; raw runs in the shared study
data dir): `pool_sha 3227f638bae7cfbe…` (16 sources, 726 items), profile `laptop-shared`, `workers 2`
of 18 cores, `n 5`; journeys `warm_build_p50_ms 75 503`, `compose_p50_ms 38 339`,
`grab_p50_ms 15 466`, `cold_first_p50_ms 65 628`; family shares `templates 53.0`, `critic 17.6`,
`arrangements 13.5`, `settle_pinned 10.4`, `axes_trials 7.9`, `crowns 5.6`, `facts 5.4`,
`editorial 2.1`. `tolerance 1.50` with `tolerance_basis`: three runs at the same pool
(38 339 / 48 157 / 55 227 ms p50; max/min 1.44 under load 15–19) — a bare ×1.05 would have flapped.

The open-edition rows were measured on the current tree at the local stack (adapter-node build +
API on a disposable Postgres, one curated 7-page edition, 8 items; warm open, n=10 after 1 warm-up,
`--kind both` also collected 10 cold opens): `open_edition_p50_ms 120` (warm first-sheet p50;
TTFB p50 33.8 ms, LCP p50 114 ms, DOM 938 nodes, plan p50 0.7 ms cached), and
`bytes.open_edition_plan_gzip_bytes 13 301` (224 355 B decoded; warm transfer 0 from memory cache,
cold transfer 13 601 B). API/SQL per load: 9 calls / 22 statements warm (10 / 24 cold), 9 distinct
FastAPI routes warm / 10 cold (one request per route; cold adds `/v1/editions/{edition_id}/plan`).
The snapshot's open-edition span rows were recorded from a telemetry dir holding only the measured
probe run (20 opens: 10 warm, 10 cold; the warm-up and earlier failed runs excluded), so
`open_edition.detail` / `.web` n=20 and `.plan_api` n=10; `make eval` reads every `*.duckdb`
segment and `web_spans*.jsonl` in `--perf-dir`, so a pooled dir pools those rows. Raw samples:
`harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json`.

## Read-path targets (the target row of the ladder)

The scout study's targets are carried as `target` on the rows that measure them, and printed on the
ladder line (`… → 10x … · target ≤ …`). They are the row's own unit, p50:

| row | target (p50) | measured by |
|---|---|---|
| TTFB of `GET /papers/[slug]/editions/[number]` | ≤ 200 ms | `open_edition.ttfb` (`target 200`) |
| first sheet painted | ≤ 1 s | `open_edition` (`target 1000`, journey pin `open_edition_p50_ms`) |
| plan wire, first page of a 60-item edition | ≤ 5 KB gzip | `scripts/probes/open_edition_probe.py` plan bytes; a first-page slice is the `page-plan-wire-1` output — not yet a separate probe metric |
| plan wire, 60-item frame | ≤ 45 KB gzip | `open_edition.plan_bytes` (`target 45000`, pin `open_edition_plan_gzip_bytes`) |

The targeted open-edition rows carry a `fixture` field so a scorecard or ladder reader does not
take the target as met on the wrong page: the row line and the ladder line print
`measured on 7-page / 8-item edition` (the plan-bytes row adds `(target is the 60-item frame)`)
until `open_edition_probe.py` runs against a 60-item edition.

## How a later lane adds a row (data, not prose)

Edit `harness/perf/journeys.toml`: add a `[[row]]` with `id`, `label`, `kind`
(`journey|stage|family|source`), `parent` (the journey its share % is taken against), `source`
(an existing kind: `bench`, `bench_family`, `span_job`, `span_job_first`, `span_stage`,
`span_source`, `source_rows`, `product_span`, `browser_journey`, `web_span`), `stage`, `pin` (a
pin key or `""`), `why`, and for the new kinds `metric`/`mode` (browser_journey) or `route`
(web_span), plus optional `unit` (`ms` default or `bytes`; a bytes pin lives in the baseline
`bytes` map) and `target` (the read-path target in the row's unit).
`scripts/tests/test_eval.py` fails if a listed row has no known source or no NOT MEASURED reason;
every row is either measured or says why. Optional `fixture` names the page a target was measured
on; the scorecard row and ladder line print it beside that row. A brand-new measurement kind (a
pictures stage, a grab per-source table with names) is one reader branch in `eval_sources.py`
plus that row.

## Honesty rules (ecosystem-scout §E/§(b))

The table is the product; the raw samples in `--json` are the evidence (re-grade from JSON with no
re-measure). Warm-up issues are dropped before samples are taken (hyperfine); outliers are flagged
(Tukey fences); a claimed speedup needs **n ≥ 10** (benchstat), median with the 95 % median interval,
and overlapping intervals print **not significant** (pyperf) — the baseline capture here has n=5
for compose and n=1–2 for the journeys, so its numbers set the pin, not a speedup claim. `share %`
is always of the **measured parent wall**; p50s are never summed (warm-build is the job span's
measured wall, not refresh p50 + compose p50 + persist p50).

## What the eval cannot see (limits)

- **Families are nested, not a partition**: critic runs inside the walk phases, so role shares sum
  past 100 % (102.2 % at baseline) — expected.
- **No desk, candidate or content dimension** in spans (privacy/cardinality): the closed stage
  vocabulary is fixed names only; per-job aggregation can hide one slow question inside a family.
- **Bench = one composer, one style, one frozen pool (16 sources / 726 items), 2 frames, one
  machine**; the lake's real-job spans are the production reading, the bench is the controlled one.
- **Live grab variance**: refresh hits 16 live sources under a 20 s (300 s first-edition) deadline;
  its p50 carries the calibrated profile tolerance, shares are load-robust. On a fresh clone with no
  telemetry dir, grab/warm-build/cold-first print NOT MEASURED with that reason.
- **`open-edition`** is NOT MEASURED until the shared records data dir holds browser probe samples
  (the eval does not run the browser; run `scripts/probes/open_edition_probe.py` first). The probe
  measures one seeded edition on a local stack; the whole-frame plan bytes are for that fixture,
  not a 60-item edition until the probe is pointed at one, and SQL is null on a fake API (never 0).
  Cold and warm are separate sample kinds; the journey row reads `mode = "warm"`.
- **Profiles**: tolerance is recorded per profile (`journeys.toml` `[tolerance]`); a profile with no
  repeat is provisional. Full eval costs ~4–5 min; `--fast` ~1.5–2 min and never records.
