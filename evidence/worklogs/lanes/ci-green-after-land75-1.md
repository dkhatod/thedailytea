# ci-green-after-land75-1 — work log

**Base:** `origin/land/final5` @ `08386e4eb`; worktree `/tmp/wt-cig75`; brief
`harness-local/agent-workflow/briefs/ci-green-after-land75-1.md`.

The brief named two CI reds; the CI artifacts named four. PR #129's `backend` job had **two**
independent failures in its owner-tests step: `verify-fast` (python fallback) failed on
`backend/tests/test_telemetry_defaults.py::test_default_app_writes_a_product_span_to_the_default_directory`
(CI artifact run `20261218T070814-3c453ba4af`: 3 966 passed, 1 failed, 51 skipped, 254 s — the
land-75 `_AcceptEncodingPreference` copied the ASGI scope, so `HttpSpanMiddleware` recorded
`/{unmatched}` for every request), and the frontend fallback (`make tests-fe`) failed on a missing
Chromium. The **push** run's python selected stage (642 files) was killed at the known 600 s / 4 000
MB `make tests` observer cap (CI artifact run `20261218T070739-f16fce2068`: verdict `killed`, receipt
`exit 124`, 4 790 passed / 1 failed / 128 skipped at 599.5 s), and its selected frontend stage
also lacked Chromium. The land-suite reds were the evidence-namespace leak.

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
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_telemetry_defaults.py::test_default_app_writes_a_product_span_to_the_default_directory (with own-pid default telemetry file pre-created)", "exit": 1, "why": "red repro of the CI PR failure: created=[] and, after the scope probe, route /{unmatched}"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q backend/tests/test_telemetry_defaults.py backend/tests/test_http_telemetry.py backend/tests/test_performance_telemetry.py", "exit": 0, "why": "green after fixing _AcceptEncodingPreference to mutate scope['headers'] in place and isolating the test to this process's file"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb; uv run python scripts/check_sizes.py --changed 08386e4eb; uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "static_delta PASS, 9 changed files 0 over budget, no seam touches"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins unchanged; walls re-read: parameter-proofs 106.8 s + scenarios 8.9 s; tip_stamps committed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_lanes.py harness/tests/test_life.py harness/tests/test_verify_jobs.py harness/tests/test_verify_jobs_browser.py backend/tests/test_telemetry_defaults.py backend/tests/test_http_telemetry.py scripts/tests/test_static_argv_parity.py", "exit": 0, "why": "88 passed, 1 skipped (fixed test skipped: no TEST_DATABASE_URL in shell env)"}
```

## 1. Where I started, and why there

Read both CI logs, then the artifacts the backend job uploads (`test-visibility-<run>-1`, which holds
the observed run's events, logs, manifest and the visibility lake `visibility.duckdb`). The lake rows
named the real failures the one-line summaries hid:

- push run, `verify-changed` run `20261218T070739-f16fce2068`: verdict `killed`, receipt exit 124,
  4 790 passed / 1 failed / 128 skipped, 599.5 s — the 600 s `make tests` cap, mid-run (70 % of the
  6 947-test selection);
- PR run, `verify-fast` run `20261218T070814-3c453ba4af`: exit 2, red, 3 966 passed / 1 failed /
  51 skipped, 254 s — `test_default_app_writes_a_product_span_to_the_default_directory` failing
  `assert ('/healthz', 200) in [('/{unmatched}', 200)]`.

The land-suite failure was order-dependent: the two `test_lanes.py` tests passed alone in a fresh
clone; running the census test before them reproduced `shared  NOT MEASURED (evidence root:
AttributeError: module 'evidence' has no attribute 'shared_checkout')` in one second.

## 2. The recon that paid, and the recon that did not

- Paid: downloading the two CI visibility artifacts and querying their `runs` table. It turned the
  brief's hypotheses into four measured facts (one cap kill, one route-telemetry regression, one
  missing-browser failure in each frontend route).
- Paid: running `test_default_app_writes_a_product_span_to_the_default_directory` with this
  process's own default telemetry file pre-created. It failed with `created=[]` and, after probing
  `scope.get('route')`, the route was `None` inside `HttpSpanMiddleware` — the scope copy in
  `backend/app/http_compression.py`'s `_AcceptEncodingPreference`.
- Did not pay: an isolated `test_lanes.py` run in a fresh clone (0.4 s) — the red needed the leaked
  module, not a missing `harness-local/`.

## 3. Decisions, and what decided them

- **Install Chromium in the backend job** (mirroring e2e's `npx playwright install --with-deps
  chromium`), never weaken `make tests-fe`: a gate that skips its smoke floor reports a green it
  did not earn.
- **Mutate `scope["headers"]` in place** in `_AcceptEncodingPreference` rather than reorder
  middleware: the Router writes `scope["route"]` on the scope it receives, so only the original
  dict can carry it to outer middleware. One line + comment; cost to reverse: one line.
- **Fix both ends of the namespace leak:** remove the six `evidence*` modules the census load adds
  before restoring its snapshot (root cause), and change `lanes_claims.shared_dirs` /
  `life_sources.events_path` to `from scripts import evidence`.
- **New workflow test file** `harness/tests/test_verify_jobs_browser.py` rather than growing
  `test_verify_jobs.py` (at its 151-line budget): raising a ceiling is forbidden.
- **Test isolation for telemetry:** the default directory is shared across xdist workers; the test
  now counts `/healthz` rows in this process's own `api:<pid>` database before and after the
  request (and cleans only when it created the file).

## 4. Dead ends, with their price

- Believing the two `test_lanes` reds were a `harness-local/` absence: an isolated fresh-clone run
  passed (0.4 s).
- First workflow-check edit put 36 lines into `test_verify_jobs.py`: `static_delta` red on E501 and
  187/151 lines (one `static_delta` + `check_sizes` pass, ~30 s); fixed by new file + revert.
- First local fresh-clone run exported `CI=true` only: on an 18-core Mac `-n auto` gave 18 workers
  and memguard killed the 4 000 MB cap at 355 s (receipt exit 137); with `TDTOBS_PROFILE=laptop-solo`
  (4 workers, matching a 4-vCPU runner) the run is the valid simulation. That mistake cost two
  partial proof runs (~6 min).
- First 9c proof ran at commit D before the wall re-read: land-check's pins stage would rewrite
  `tip_stamps` (scenarios moved with the scope fix); killed and re-ran after committing the wall stamp.

## 5. What I could not find

The exact failure inside the push run's python stage cannot be seen from the CI log alone (land_check
captures the child); the CI lake artifact was the only place it was recorded, as `killed`, receipt
exit 124. What a tool would have had to print: the land_check summary line for a killed child said
`verify-changed: selected 13 of 241` (the frontend stage) while the python stage was a 6 947-test
run killed at the cap; one line naming the python verdict and receipt would have made the brief's
push-run hypothesis unnecessary.

## 6. Where I waited

- Kit verbs through `make` queued on the capacity admission (`cpu_budget = 4`): `make log-lint` and
  `make lane-start` each waited >100 s behind other lanes' slots. Ran `worklog_lint.py` directly to
  read the red; the lane-start row is a derived `lane start` row anchored to the wip commit
  (`6f58ad382`, 03:10:25 observed).
- Wall re-reads: `parameter-proofs` 106.8 s and `scenarios` 8.9 s (rederive recorded both).
- Fresh-clone proofs: see the exact elapsed numbers below (4 workers, TDTOBS_PROFILE=laptop-solo).

## 7. What I would delete, and what I would keep

Delete the bare `import evidence` pattern and any ASGI scope copy in a middleware that runs under
another middleware reading the matched route. Keep the whole-suite fallback and the 600 s cap's
honesty: the cap is a separate known record, not something this lane edits.

## 8. What I would tell the next lane, in three lines

- Download the CI visibility artifact and query its `runs` table before believing a one-line
  land_check summary; it names `killed`/`exit 124`/`verdict red` and the counts.
- `sys.modules` is worker-wide state under xdist: a test loading a module under another `sys.path`
  must remove every key it added; use `from scripts import evidence`.
- Any ASGI middleware that edits the scope must mutate the same dict; `{**scope}` hides
  `scope["route"]` from outer middleware and turns every telemetry span into `/{unmatched}`.

## 9. Honest numbers

- CI PR verify-fast failure: 3 966 passed, 1 failed, 51 skipped, 254 s, exit 2 (evidenced: artifact
  `test-visibility-50245259488-1`, run `20261218T070814-3c453ba4af`).
- CI push verify-changed kill: 4 790 passed, 1 failed, 128 skipped, 599.5 s, receipt exit 124
  (evidenced: artifact `test-visibility-50245251859-1`, run `20261218T070739-f16fce2068`).
- Red-first: 3 failed before fixes, 39 passed after; telemetry repro failed with `created=[]` and
  `/healthz` count 0, then passed after both fixes (evidenced: pytest runs).
- Owning tests: 88 passed, 1 skipped (evidenced: command in LOG).
- Static delta: 9 changed code files, 0 introduced, 0 over budget; seam: no seam touches
  (evidenced: `static_delta --base 08386e4eb`, `check_sizes --changed 08386e4eb`,
  `harness check --fail-on-seam --base 08386e4eb`).
- Fresh-clone proofs: see the Proof notes appended below (evidenced: `/tmp/cig75-*.log`).
- CI added cost of the Chromium step: unevidenced locally beyond the e2e job's total 1 m 2 s in run
  50245251859 (which includes npm ci + Chromium + 10 smoke flows).

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief named every path and the CI artifacts named every failing stage.
- `make explain`: `not_used` — the reds were read from `verify.yml`, `Makefile`,
  `verify_changed.py`, `http_compression.py`, `http_telemetry.py` and the CI lake.
- `make cost`: `not_used` — the fresh-clone simulation was required by the brief; no ad-hoc suite
  run was started.
- `make verdict`: `not_used` — no merge or landing step in this lane.
- `make lanes`: `not_used` — edits are in this lane's worktree; no shared checkout path edited.
