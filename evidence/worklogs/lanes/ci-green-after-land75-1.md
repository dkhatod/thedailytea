# ci-green-after-land75-1 — work log

**Base:** `origin/land/final5` @ `08386e4eb`; worktree `/tmp/wt-cig75`; brief
`harness-local/agent-workflow/briefs/ci-green-after-land75-1.md`. Two CI reds at the floor:
the backend job's owner-tests exit 2 (verify-changed frontend fallback runs Playwright without a
browser) and two `scripts/tests/test_lanes.py` reds in CI's fresh clone.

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
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 1, "why": "first run: test_verify_jobs.py E501 + 187/151 budget; split check into new browser test file, reverted that file"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb; uv run python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "static_delta PASS, 0 introduced; 6 changed files, 0 over budget"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "no seam touches detected (gated doc change only)"}
```

## 1. Where I started, and why there

Read the two CI logs before touching the tree. The PR run's owner-tests line named the frontend
fallback directly (`floor make tests-fe`, 362.3 s); the push run's summary named a selected frontend
line (`selected 13 of 241 … colocated e2e (7 in 1 route dir(s)) + vitest related`), which a selected
`.e2e.ts` reaches Playwright too — both routes need Chromium that only the e2e job installed.

The land-suite red was order-dependent: the two `test_lanes.py` tests passed in a fresh clone when
run alone. Running the census test (`test_land_train_derived_docs.py::test_census_consumer_counts_never_count_mutable_state`)
before them reproduced both failures exactly: `shared  NOT MEASURED (evidence root: AttributeError:
module 'evidence' has no attribute 'shared_checkout')`.

## 2. The recon that paid, and the recon that did not

- Paid: running the census test + the two lane tests in one process reproduced the CI red in 1 s.
  The census test loads `evidence/projection/census.py` with `scripts/` off `sys.path`, which
  caches the repo's `evidence/` namespace package in `sys.modules`; its `finally` restored the
  keys that existed before but never removed the six modules the load created.
- Paid: `uv run python scripts/verify_changed.py --base <base> --plan` showed the two frontend
  routes (PR base `db5085eb`: frontend deletion → `make tests-fe`; push base `9c079cb3b`: no
  vitest relation → `make tests-fe`).
- Did not pay: an isolated `test_lanes.py` run in the fresh clone (0.4 s) passed; the red needed
  the leaked module, not a missing `harness-local/`.

## 3. Decisions, and what decided them

- **Install Chromium in the backend job**, mirroring the e2e job's command, rather than weakening
  `make tests-fe` to skip Playwright: a gate that silently skips its smoke floor reports a green it
  did not earn. The happy path installed node_modules and rg; the fallback's browser is a job
  dependency. Cost to reverse: one workflow step.
- **Fix both ends of the namespace leak:** remove the `evidence*` modules the census test adds before
  restoring its snapshot (root cause), and change `lanes_claims.shared_dirs` / `life_sources.events_path`
  to `from scripts import evidence` so a poisoned `sys.modules['evidence']` cannot make them read
  the wrong module silently. `test_evidence_lane_start.py` already carried that lesson; these two
  call sites had not applied it.
- **New test file for the workflow check** instead of growing `harness/tests/test_verify_jobs.py`:
  its recorded budget is 151 and it sits at 151; raising a ceiling is forbidden, so the Chromium
  assertion lives in `harness/tests/test_verify_jobs_browser.py`.

## 4. Dead ends, with their price

- Believing the two `test_lanes` reds were a `harness-local/` absence: an isolated fresh-clone run
  passed; cost one run (0.4 s) and reading the fixture.
- First workflow-check edit put 36 lines into `test_verify_jobs.py`: static_delta red on E501 and
  187/151 lines; cost one `static_delta` + `check_sizes` pass (~30 s); fixed by new file + revert.
- Running the fresh-clone proof with no `CI` env selected `laptop-shared` (2 workers) instead of the
  workflow's `ci` rung; killed it at ~3 min and mirrored `CI=true` (GitHub's env) — recorded below.

## 5. What I could not find

Whether GitHub's runner would have run the push base's selected 642-test python set to completion
under the known 600 s / 4 000 MB `make tests` observer cap; the local run is recorded in section 9.
The CI log captures only land_check's one-line summary, so the exact child failure behind the
backend job's exit 2 had to be inferred from the plan and the missing browser (confirmed by the
`tests-fe` recipe: `npx playwright test --grep @smoke`).

## 6. Where I waited

Fresh-clone proofs (`make land-check BASE=9c079cb3b`, `BASE=db5085eb`, `make land-suite`) are the
only real waits; the exact seconds are recorded in the proof notes below.

## 7. What I would delete, and what I would keep

Delete the bare `import evidence` pattern from every script (two sites fixed; the tracked
`evidence/` namespace package makes it order-dependent). Keep the whole-suite fallback: it is the
honesty of `verify-changed`, and the cost was an undeclared runner dependency, not the fallback.

## 8. What I would tell the next lane, in three lines

- `sys.modules` is worker-wide state under xdist: a test that loads a module under a different
  `sys.path` must remove every key it added, not only restore the ones it saw.
- `import evidence` is never the sibling script when `scripts/` is off the path or another test
  cached the repo's `evidence/` namespace; use `from scripts import evidence`.
- The backend CI job runs `make land-check` and therefore `make tests-fe`; Chromium must be
  installed before the floor, exactly as the e2e job does.

## 9. Honest numbers

- `evidence` leak reproduction: one command, ~1 s, reproduced both CI reds (evidenced: command
  output above).
- Red-first: 3 failed before fixes, 39 passed after (evidenced: pytest runs).
- Static delta: 6 changed code files, 0 introduced, 0 over budget after split (evidenced:
  `static_delta --base 08386e4eb` PASS; `check_sizes --changed 08386e4eb` exit 0).
- Fresh-clone land-check / land-suite seconds: see proof notes committed below (evidenced by the
  fresh-clone logs; copy the exact lines into the report).
- Estimate of CI cost added by the Chromium step: unevidenced local simulation; the e2e job's total
  (npm ci + Chromium + 10 smoke flows) was 1 m 2 s in run 50245251859 — the backend already pays
  `npm ci`, so the added install is bounded by that job's full time (evidenced from the CI run).

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief named every path and the CI logs named every failing stage.
- `make explain`: `not_used` — the reds were read from `verify.yml`, `Makefile`, `verify_changed.py`
  and `test_lanes.py` directly.
- `make cost`: `not_used` — the fresh-clone simulation was required by the brief; no ad-hoc suite
  run was started.
- `make verdict`: `not_used` — no merge or landing step in this lane.
- `make lanes`: `not_used` — edits are in this lane's worktree; no shared checkout path edited.
