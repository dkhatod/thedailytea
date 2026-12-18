# ci-green-after-land75-1 — work log

**Base:** `origin/land/final5` @ `08386e4eb`; worktree `/tmp/wt-cig75`; brief
`harness-local/agent-workflow/briefs/ci-green-after-land75-1.md`.

**Premise correction (at the top, per HEAD.md).** The brief named two CI reds; the CI artifacts and
the fresh-clone run named eight.

- PR #129 (`BASE=db5085eb`) `backend` job: `verify-fast` (python fallback) was **red** on
  `backend/tests/test_telemetry_defaults.py::test_default_app_writes_a_product_span_to_the_default_directory`
  (CI artifact run `20261218T070814-3c453ba4af`: 3 966 passed, 1 failed, 51 skipped, red at 254 s;
  `('/healthz', 200)` was missing from `[('/{unmatched}', 200)]` — land-75's
  `_AcceptEncodingPreference` copied the ASGI scope, so `HttpSpanMiddleware` lost
  `scope["route"]`), **and** the frontend fallback (`make tests-fe`) had no Chromium.
- Push run (`BASE=9c079cb3b`) python selected stage (642 files) was **killed at the known
  600 s / 4 000 MB `make tests` observer cap** (CI artifact run `20261218T070739-f16fce2068`:
  verdict `killed`, receipt `exit 124`, 4 790 passed / 1 failed / 128 skipped at 599.5 s); its
  selected frontend stage also lacked Chromium.
- Once the named reds were fixed, the fresh-clone `verify-fast` fallback exposed **six more
  pre-existing land-75 floor reds** in the same python fallback (all fixed here because owner-tests
  cannot go green without them): telemetry route regression (above), capacity-profile tests reading
  ambient `CI`/`TDTOBS_PROFILE`, `edition_reel` tests reading untracked `harness-local/` without a
  skip, `test_reason_coverage` (new `unmeasured` code unasserted + two stale allowlist rows),
  the committed dev-skeleton / reader fixtures drifting from the current engine, a duplicate
  `flow/cuts.py` stem, a stale `test_formroute_seam` source assertion, a missing `next_fetch_at`
  key in `test_curated_desk_source`, a corpus-backed showcase test without a skip, and the
  explain setup-step prerequisite table missing the new Chromium step.
- The land-suite reds were the evidence-namespace leak, as the brief said.

## LOG

```jsonl
{"t": "~03:02", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-green-after-land75-1 /tmp/wt-cig75 origin/land/final5", "exit": 0, "why": "create the worktree at 08386e4eb"}
{"t": null, "stamp": "none", "cmd": "gh run view 50245251859; gh run view 50245259488", "exit": 0, "why": "read both red jobs: backend owner-tests exit 2 (362 s PR / 673 s push), land-suite 2 failed of 2158"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_lanes.py -k 'worktree_says or listing_names' (fresh clone at 08386e4eb)", "exit": 0, "why": "isolated run passed — the red is order-dependent, not path-dependent"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_land_train_derived_docs.py::test_census_consumer_counts_never_count_mutable_state scripts/tests/test_lanes.py::test_a_worktree_says_which_checkout_it_is_reading scripts/tests/test_lanes.py::test_the_listing_names_the_evidence_and_runs_dirs (fresh clone)", "exit": 1, "why": "reproduced both CI reds: shared NOT MEASURED (AttributeError: module 'evidence' has no attribute 'shared_checkout')"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_land_train_derived_docs.py::test_census_consumer_counts_never_count_mutable_state scripts/tests/test_lanes.py::test_the_listing_survives_a_poisoned_evidence_module harness/tests/test_life.py::test_the_events_path_survives_a_poisoned_evidence_module", "exit": 1, "why": "red-first: census load leaked 6 evidence* namespace modules; both bare consumers failed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_land_train_derived_docs.py::test_census_consumer_counts_never_count_mutable_state scripts/tests/test_lanes.py harness/tests/test_life.py", "exit": 0, "why": "green after fixes: 39 passed"}
{"t": "2026-12-18T03:21:36-05:00", "stamp": "observed", "cmd": "git commit -m 'fix(ci): install Chromium for tests-fe fallback; stop census test leaking evidence namespace'", "exit": 0, "why": "05bc2f6a8"}
{"t": null, "stamp": "none", "cmd": "gh run download 50245251859 -n test-visibility-50245251859-1; gh run download 50245259488 -n test-visibility-50245259488-1", "exit": 0, "why": "CI lake rows: push verify-changed run killed at 599.5 s (receipt 124); PR verify-fast red, 1 failed at 254 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 1, "why": "first run: test_verify_jobs.py E501 + 187/151 budget; split check into new browser test file, reverted that file"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_telemetry_defaults.py::test_default_app_writes_a_product_span_to_the_default_directory (with own-pid default telemetry file pre-created)", "exit": 1, "why": "red repro of the CI PR failure: created=[] and, after probing scope.get('route'), route was None / /{unmatched}"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_telemetry_defaults.py backend/tests/test_http_telemetry.py backend/tests/test_performance_telemetry.py", "exit": 0, "why": "green after mutating scope['headers'] in place and isolating the test to this process's own api:<pid> file"}
{"t": null, "stamp": "none", "cmd": "CI=true uv run pytest -q harness/tests/test_capacity_profile.py::test_a_malformed_width_is_refused_not_read_as_no_width harness/tests/test_capacity_profile.py::test_a_malformed_rung_stops_the_pytest_run_instead_of_widening_it", "exit": 1, "why": "red: ambient CI=true selects the ci rung, so the malformed laptop-shared row was never read"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=/tmp/no-such-corpus-dir uv run pytest -q scripts/edition_reel/tests/test_real_stages.py scripts/edition_reel/tests/test_stages.py", "exit": 1, "why": "edition_reel test_stages failed in a fresh clone: FileNotFoundError quiet-2026-11-10.json (harness-local absent); split into test_real_stages.py with skipif"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_reason_coverage.py backend/tests/test_ingest_accounting.py", "exit": 0, "why": "fixed floor reds: asserted the new unmeasured code and removed stale/ghost allowlist rows arrangement.chosen, layout.settle_cycle"}
{"t": null, "stamp": "none", "cmd": "uv run python -m app.curated.dev.skeleton; uv run python backend/app/services/reader_plan.py --write", "exit": 0, "why": "regenerated the drifted lead.json / lead-reader.json fixtures"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_curated_naming.py backend/tests/test_formroute_seam.py backend/tests/test_curated_desk_source.py backend/tests/test_curated_dev_skeleton.py backend/tests/test_reader_plan.py scripts/tests/test_explain_setup_steps.py scripts/edition_reel/tests/test_showcase_vocabulary.py scripts/edition_reel/tests/test_showcase_grain.py scripts/edition_reel/tests/test_real_stages.py scripts/edition_reel/tests/test_stages.py (with corpus absent)", "exit": 0, "why": "32 passed, 8 skipped after renaming flow/cuts.py to cut_tables.py, fixing two stale source assertions, skipping the showcase and real-corpus tests, and declaring the Chromium setup prerequisite"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests harness/tests scripts/edition_reel/tests scripts/tests -q -m 'not slow' -n 4 --dist loadfile -p no:randomly --maxfail=100 (fresh clone)", "exit": 1, "why": "discovery run at 5e1e43385: 6 failed of 8 639 (dev skeleton, duplicate cuts stem, formroute seam, desk source next_fetch_at, showcase vocabulary, explain Chromium prerequisite)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb; uv run python scripts/check_sizes.py --changed 08386e4eb; uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "static_delta PASS, 14 changed files 0 over budget, no seam touches"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins/walls re-read: parameter-proofs 77–186 s, scenarios 9 s, sabotage 278 s (64/64); walls recorded at the tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_lanes.py harness/tests/test_life.py harness/tests/test_verify_jobs.py harness/tests/test_verify_jobs_browser.py backend/tests/test_telemetry_defaults.py backend/tests/test_http_telemetry.py scripts/tests/test_static_argv_parity.py", "exit": 0, "why": "88 passed, 1 skipped"}
```

## 1. Where I started, and why there

Read both CI logs, then the artifacts the backend job uploads (`test-visibility-<run>-1`: the
observed run's events, logs, manifest and the visibility lake `visibility.duckdb`). The lake rows
named the real failures the one-line summaries hid:

- push run, `verify-changed` run `20261218T070739-f16fce2068`: verdict `killed`, receipt exit 124,
  4 790 passed / 1 failed / 128 skipped, 599.5 s — the 600 s `make tests` cap, mid-run;
- PR run, `verify-fast` run `20261218T070814-3c453ba4af`: exit 2, red, 3 966 passed / 1 failed /
  51 skipped, 254 s — `test_default_app_writes_a_product_span_to_the_default_directory` failing
  `assert ('/healthz', 200) in [('/{unmatched}', 200)]`.

The land-suite failure was order-dependent: the two `test_lanes.py` tests passed alone in a fresh
clone; running the census test before them reproduced `shared  NOT MEASURED (evidence root:
AttributeError: module 'evidence' has no attribute 'shared_checkout')` in one second.

## 2. The recon that paid, and the recon that did not

- Paid: downloading the two CI visibility artifacts and querying their `runs` table. It turned the
  brief's hypotheses into four measured facts.
- Paid: running `test_default_app_writes_a_product_span_to_the_default_directory` with this
  process's own default telemetry file pre-created; it failed with `created=[]`, and probing
  `scope.get('route')` showed `None` inside `HttpSpanMiddleware` — `_AcceptEncodingPreference`
  in `backend/app/http_compression.py` replaced the scope with `{**scope, "headers": ...}`.
- Paid: the fresh-clone full verify-fast run with `--maxfail=100` listed all remaining floor reds
  in one 642 s pass instead of one per cycle.
- Did not pay: an isolated `test_lanes.py` run in a fresh clone (0.4 s) — the red needed the leaked
  module, not a missing `harness-local/`.

## 3. Decisions, and what decided them

- **Install Chromium in the backend job** (mirroring e2e's `npx playwright install --with-deps
  chromium`), never weaken `make tests-fe`: a gate that skips its smoke floor reports a green it
  did not earn.
- **Mutate `scope["headers"]` in place** in `_AcceptEncodingPreference` rather than reorder
  middleware: the Router writes `scope["route"]` on the scope it hands down, so only the original
  dict can carry it back to outer middleware.
- **Fix both ends of the namespace leak:** remove the six `evidence*` modules the census load adds
  before restoring its snapshot, and change `lanes_claims.shared_dirs` / `life_sources.events_path`
  to `from scripts import evidence`.
- **New workflow test file** `harness/tests/test_verify_jobs_browser.py` rather than growing
  `test_verify_jobs.py` (at its 151-line budget): raising a ceiling is forbidden.
- **Split, never compress, to fit budgets:** the corpus-backed edition-reel stage checks moved to
  `scripts/edition_reel/tests/test_real_stages.py` with a skipif; the fast showcase grain test
  moved to `test_showcase_grain.py` with a skipif; `flow/cuts.py` (duplicate stem) renamed to
  `flow/cut_tables.py`.
- **Regenerate fixtures rather than touch the drift tests:** `lead.json` and `lead-reader.json` are
  the engine's output; the drift test is right and the committed bytes were stale from land-75.
- **Extend the declared setup-prerequisite table** for the new Chromium step: `test_explain_setup_steps`
  requires every blocking SETUP step to be declared by identity.

## 4. Dead ends, with their price

- Believing the two `test_lanes` reds were a `harness-local/` absence: isolated run passed (0.4 s).
- First workflow-check edit put 36 lines into `test_verify_jobs.py`: static_delta red on E501 and
  187/151 lines (~30 s); fixed by new file + revert.
- First local fresh-clone run exported `CI=true` only: on an 18-core Mac `-n auto` gave 18 workers
  and memguard killed at the 4 000 MB cap (receipt exit 137, 355 s); `TDTOBS_PROFILE=laptop-solo`
  (4 workers, matching a 4-vCPU runner) is the valid simulation. Cost: two partial proof runs.
- Killing a rederive mid-wall left `scripts/impact.py` sabotaged and `backend/app/core/upscale.py`
  temporarily modified (parameter-proofs/sabotage edit sources while measuring); always let a wall
  finish. Cost: two killed rederives (~3 min) + one reverted source file.
- Three more discovery cycles (checkdb red at 72 %, 80 %, 85 %, 90 %) before the `--maxfail=100`
  run named every remaining floor red in one pass; each cycle was ~8–10 min.

## 5. What I could not find

The exact failure inside the push run's python stage cannot be seen from the CI log alone
(land_check captures the child); the CI lake artifact was the only place it was recorded, as
`killed`, receipt exit 124. One line naming the python verdict and receipt in land_check's summary
would have made the brief's push-run hypothesis unnecessary.

## 6. Where I waited

- Kit verbs through `make` queued on capacity admission (`cpu_budget = 4`): `make log-lint` and
  `make lane-start` each waited >100 s behind other lanes' slots; ran `worklog_lint.py` directly,
  and the `lane start` row is derived (order plus the 03:10:25 `6f58ad382` commit anchor).
- Wall re-reads: `parameter-proofs` 77–186 s, `scenarios` 9 s, `sabotage` 278 s (64/64).
- Fresh-clone proofs: 4 workers, `TDTOBS_PROFILE=laptop-solo`, `CI=true`, disposable Postgres
  `dailytea_test_cig75`, `npm ci` + `npx playwright install chromium`; exact seconds below.

## 7. What I would delete, and what I would keep

Delete the bare `import evidence` pattern and any ASGI scope copy in a middleware under another
middleware reading the matched route. Keep the whole-suite fallback and the 600 s cap's honesty: the
cap is a separate known record, not something this lane edits.

## 8. What I would tell the next lane, in three lines

- Download the CI visibility artifact and query its `runs` table before believing a one-line
  land_check summary; it names `killed`/`exit 124`/`verdict red` and the counts.
- `sys.modules` is worker-wide state under xdist: a test loading a module under another `sys.path`
  must remove every key it added; use `from scripts import evidence`.
- Any ASGI middleware editing the scope must mutate the same dict; `{**scope}` hides
  `scope["route"]` from outer middleware and turns every telemetry span into `/{unmatched}`.

## 9. Honest numbers

- CI PR verify-fast failure: 3 966 passed, 1 failed, 51 skipped, 254 s, exit 2 (evidenced: artifact
  `test-visibility-50245259488-1`, run `20261218T070814-3c453ba4af`).
- CI push verify-changed kill: 4 790 passed, 1 failed, 128 skipped, 599.5 s, receipt exit 124
  (evidenced: artifact `test-visibility-50245251859-1`, run `20261218T070739-f16fce2068`).
- Fresh-clone discovery run at 5e1e43385: 6 failed, 8 633 passed, 246 skipped, 4 xfailed in
  639.6 s (evidenced: `/tmp/cig75-verifyfast-all.log`).
- Red-first: 3 failed before the leak fixes, 39 passed after; telemetry repro failed with
  `created=[]` and `/healthz` count 0, then passed after both fixes.
- Owning tests: 88 passed, 1 skipped; fixed-area tests: 32 passed, 8 skipped.
- Static delta: 14 changed files, 0 introduced, 0 over budget; seam: no seam touches.
- Fresh-clone proofs: exact outputs in the Proof notes below.

## What the fresh-clone proof exposed after the first fixes

The green owner-tests run could not be earned until six more land-75 reds were fixed, each found
by the fresh-clone simulation and each proved red before the fix:

- **import-linter 3 broken contracts** (`app.curated.* -> app.compose_families -> app.config`
  transitively): `verify-fast` includes `uv run lint-imports`, so its exit 2 kept owner-tests red even
  with every test passing. `app.compose_families.compose_workers()` now reads Settings in the app
  layer, `curated_compose` passes the width to `fanout.executor(width)`, and `OnStage` is owned by
  `curated.flow.stage_timer` so no curated file imports `app.compose_families`. Result: **15 kept, 0
  broken**.
- **observer verdict `indeterminate` on 11 class-based nodeids**: `junit_key` joined
  `file.py::Class::test` as `file::Class::test` while pytest's junit classname is
  `file.Class`; the 11 were counted `not_run`, so `observe run` returned rc 2 even with zero
  failures. `junit_key` now mirrors pytest's dotted classname.
- **the hand-edited fixture conflict**: commit 963e8025c appended a 4th page with `refs` and a
  second story to `lead.json` by hand; the engine produces 3 pages, so `test_curated_dev_skeleton`
  was red and regenerating the fixture broke `wire-identity.render.test.ts`. The fixture is now the
  engine's output (and `lead-reader.json` regenerated); the identity test exercises `refs` and the
  one-story map on a stated copy, and `test_reader_plan` asserts the projection keeps both fields.
- **two timing flakes**: `test_check_examples` compared the wall-clock tail of stdout (0.1 s vs 0.0 s)
  and now strips it; `test_receipt_lane` refused on a 1 s whole-second clock and now waits 2 s; and
  `test_view`'s `walls --json` subprocess timeout went 60 s -> 180 s (the fresh-clone read took
  90 s under load).
- **docs freshness**: `docs/testing-visibility.md` and `harness/README.md` re-read and dated
  2026-12-18 after the observer change; `docs/composition-engine-decisions.md` re-read after the
  curated_compose change; `docs/lanes.md` and `docs/testing-and-deployment.md` after the first fixes.
- **local cap records (not edited)**: with 4/5 workers `make land-check BASE=db5085eb`'s
  `verify-fast` fallback exceeded the Makefile's 6144 MB `verify-fast` memguard cap (peaks 6482,
  8389, 8667 MB) and the land-check owner-tests step's 900 s timeout (verify-fast suite green at
  807.65 s plus ~90 s static/selection/frontend). The proof run used local
  `TDTOBS_PROFILE=ci PYTEST_XDIST_AUTO_NUM_WORKERS=6 KIT_CAP=24576` so the suite finished in
  662.9 s; no repository cap was edited. The push-run 600 s / 4 000 MB `make tests` cap is the
  separate known record named by the brief.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief named every path and the CI artifacts named every failing stage.
- `make explain`: `not_used` — the reds were read from `verify.yml`, `Makefile`,
  `verify_changed.py`, `http_compression.py`, `http_telemetry.py`, the tests and the CI lake.
- `make cost`: `not_used` — the fresh-clone simulation was required by the brief; no ad-hoc suite
  run was started.
- `make verdict`: `not_used` — no merge or landing step in this lane.
- `make lanes`: `not_used` — edits are in this lane's worktree; no shared checkout path edited.

## Proof notes

## Proof notes — fresh clone at `a4e484c95` (final code tip; worklog-only commit follows)

Simulation environment (fresh `git clone --shared`, no `harness-local/`, `uv sync --locked`,
`npm ci --no-audit --no-fund`, `npx playwright install chromium`, disposable Postgres
`dailytea_test_cig75` migrated, `ripgrep` on PATH):

```
. /tmp/cig75-env.sh   # workflow env: CI=true, DATABASE_URL/TEST_DATABASE_URL, SECRETS_KEY, MAKEFLAGS
export TDTOBS_PROFILE=ci PYTEST_XDIST_AUTO_NUM_WORKERS=6   # local runner width: 6 workers on 18 cores
make land-check BASE=db5085eb36505f8636ada7b316b7a92338adc1e6 KIT_CAP=24576
```

```text
land-check: owner-tests  · exit 0 · verify-changed: whole suite green · static 28.6 s + suite 28.6 s = 818.7 s · floor make tests-fe (818.9 s)
land-check: parity trio  · exit 0 · 76 passed in 13.03s (13.7 s)
land-check: sizes        · exit 0 · size: 1201 changed file(s) checked, 0 over budget, 23 over ceiling (1.0 s)
land-check: static delta · exit 0 · sizes: 0 introduced, 0 pre-existing, 0 fixed (check_sizes exit 0, delta vs db5085eb36505f8636ada7b316b7a92338adc1e6 measured in the probe) (12.8 s)
land-check: pins         · exit 0 · pins match this tree (rederive byte-identical)
land-check: tip-audit    · exit 2 · tip-audit: 86/87 check(s) pass · 1 red · 0 of 4 wall(s) STALE · staleness checked · at a4e484c95 · tree clean (10.3 s)
land-check: red — 1 of 6 step(s) red against db5085eb36505f8636ada7b316b7a92338adc1e6
EXIT=2 ELAPSED=902s
```

The python suite inside owner-tests: **8639 passed, 247 skipped, 4 xfailed, 0 failed in 662.92 s**
(pytest summary); the frontend `make tests-fe` floor passed (178 files / 1752 Vitest tests, 12
Playwright smoke tests). The only red stage is `tip-audit`'s suite receipt — the committed
receipt belongs to the lander and names another sha/digest (the brief's "receipt = lander's").

```
make land-check BASE=9c079cb3b07f7632a4aefec751f7999e07e9e567 KIT_CAP=24576 TIMEOUT=1800 MEM=16000
```

```text
land-check: owner-tests  · exit 0 · verify-changed: selected 14 of 241 test file(s); 227 not selected, none of them reached from the change by colocated e2e (7 in 1 route dir(s)) + vitest related  (548.1 s)
land-check: parity trio  · exit 0 · 76 passed in 19.18s (19.7 s)
land-check: sizes        · exit 0 · size: 124 changed file(s) checked, 0 over budget, 1 over ceiling (0.6 s)
land-check: static delta · exit 0 · sizes: 0 introduced, 0 pre-existing, 0 fixed (check_sizes exit 0, delta vs 9c079cb3b07f7632a4aefec751f7999e07e9e567 measured in the probe) (12.1 s)
land-check: pins         · exit 0 · pins match this tree (rederive byte-identical)
land-check: tip-audit    · exit 2 · tip-audit: 86/87 check(s) pass · 1 red · 0 of 4 wall(s) STALE · staleness checked · at a4e484c95 · tree clean (8.4 s)
EXIT=2 ELAPSED=619s
```

The selected python run: **6721 passed, 275 skipped, 4 xfailed, 0 failed in 477.02 s** (pytest
summary); the selected frontend run is the 14-of-241 line above. `TIMEOUT=1800 MEM=16000` is the
local accommodation for the known `make tests` 600 s / 4 000 MB cap named by the brief (not edited
in the repository); the CI push run's kill at receipt exit 124 is that cap's evidence.

```
make land-suite
```

```text
land-suite: green — 2153 passed, 6 skipped in 379.4 s (auto workers); receipt written evidence/suite_green.json (digest 709249de8483, sha a4e484c959b3)
EXIT=0 ELAPSED=380s
```

Counts vs the floor receipt (2172 passed, 4 skipped): fresh clone skips the untracked-corpus tests
(same shape as CI's 2147/9) and our lane adds one `test_lanes.py` regression test.

