# ci-land-78-reds-1 — fix the CI-only reds at land-78 `746ebe584`

**Wall clock:** 2026-12-18T23:21:01-05:00 → 2026-12-19T04:30:00-05:00
**Tip at start:** `746ebe584` (origin/land/final5, land-78)   **Tip at end:** `5fe6dbde2` + this log

## LOG

```jsonl
{"t": "2026-12-18T23:21:01-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-land-78-reds-1 /tmp/wt-cl78 origin/land/final5", "exit": 0, "why": "floor 746ebe584"}
{"t": null, "stamp": "none", "cmd": "CI-like fresh clone /tmp/ci-cl78 (only land/final5; CI=true TDTOBS_PROFILE=ci isolated HOME migrated TEST_DATABASE_URL npm ci rg) pytest 4 nodeids", "exit": 1, "why": "reproduced all 4 reds: picture_slice model_absent, static_changed no upstream due master branch, land_precheck clean-tree failed at derived-pins only under UTC date Dec 19"}
{"t": null, "stamp": "none", "cmd": "TZ=UTC clean-tree land_precheck repro: scripts/scripts_inventory.json last_change dated scripts_inventory.json itself (same stem) -> commit moved its own date; one re-derive stale", "exit": 1, "why": "root cause of land_precheck seven-stage red"}
{"t": null, "stamp": "none", "cmd": "pytest quick owning files (worktree) scripts/tests/test_verify_changed.py test_land_check*.py test_static_changed.py test_scripts_inventory*.py test_tests_cmd*.py backend/tests/test_picture_slice.py", "exit": 0, "why": "148 passed in 293.60 s"}
{"t": null, "stamp": "none", "cmd": "pytest -n 4 --dist loadfile scripts/tests/test_land_precheck.py (worktree)", "exit": 0, "why": "30 passed in 196.49 s"}
{"t": null, "stamp": "none", "cmd": "CI-like 4 nodeids after fix", "exit": 0, "why": "4 passed in 86.20 s (TZ=UTC isolated HOME TDTOBS_PROFILE=ci)"}
{"t": null, "stamp": "none", "cmd": "normal worktree 4 nodeids after fix", "exit": 0, "why": "4 passed in 89.97 s"}
{"t": null, "stamp": "none", "cmd": "verify-static-changed BASE=746ebe584", "exit": 0, "why": "green 14 files, comments 0 unmarked, sizes 0 over"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=746ebe584", "exit": 0, "why": "static_delta: PASS (new 0, pre-existing 0)"}
{"t": null, "stamp": "none", "cmd": "harness.py check --fail-on-seam --base 746ebe584", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "CI-like verify_changed.py --base 8b4a44baa with TDTOBS_OWNER_TESTS_CAP=1200 LAND_SUITE_WORKERS=4", "exit": 2, "why": "selected 268 of 884, static 45.4 s + tests 594.5 s = 661.8 s, inner TIMEOUT=1124 s; NOT MEASURED was gone; red for stale wall/tip stamps + uncommitted anchor in that clone, not timeout"}
```

## 1. Where I started, and why there

At `746ebe584` (land-78). Read the brief, `docs/harness/HEAD.md`, `.github/workflows/verify.yml`, `scripts/land_check.py`,
`scripts/verify_changed.py`, `Makefile` tests target, `scripts/tests_cmd.py`, and the four failing tests. Built a
CI-like clone at `/tmp/ci-cl78` (only land/final5, later origin/main only to satisfy doc-headings base, isolated HOME,
`GIT_CONFIG_NOSYSTEM=1`, `CI=true`, `TZ=UTC`, `TDTOBS_PROFILE=ci`, migrated `TEST_DATABASE_URL`, `npm ci`, `rg`).

## 2. The recon that paid, and the recon that did not

- Paid: running the exact 4 nodeids in the isolated clone produced all tracebacks; GitHub visibility artifact
  (`gh run download ... test-visibility-50432016101-1`) gave the truncated `land_precheck.py:541` failure and the
  stuck-test trace showing `_precheck` was the slow call, which pointed at derived pins rather than timing.
- Paid: `TZ=UTC` reproduction of the clean-tree test showed `scripts_inventory.json` was updated inside the precheck;
  tracing `_last_change` found it maps *any* top-level `scripts/*` file by stem, so `scripts_inventory.json` dated the
  script itself and its own derived commit made the pin stale the next re-derive.
- Paid: `make lane-start LANE=ci-land-78-reds-1`; `size_pins --write` refusal showed all changed files at/over budget,
  forcing the fix to stay inside existing line counts and the new regression test into a new unrecorded small file.
- Did not pay: attempting to fetch CI logs by reading all job logs (only summaries; observe run keeps the pytest output
  under the runner's temp cache, and the failed artifact only has the 200-char failure signature).
- Did not pay: assuming land-check `_step` timeout alone fixed owner-tests; the inner `make tests` still had its own
  600 s `TIMEOUT` until the cap is passed into the child.

## 3. Decisions, and what decided them

- **Budget carried, not duplicated**: `land_suite_config.OWNER_TESTS_CAP_ENV = TDTOBS_OWNER_TESTS_CAP` is set by
  `land_check._step` on owner-tests; `verify_changed._selected_timeout` subtracts measured static seconds + 30 s
  margin and appends `TIMEOUT=<n>` to `make tests` only. Manual `make tests` and manual `verify-changed` keep the
  Makefile default 600 s; measured CI static was 33 s of the 1200 s cap, so 30 s leaves the child timeout before the
  outer kill. `MEM` left 4000 and recorded here, not edited.
- **Model-less cheap pass**: `_state_cutout` now returns before model `choice` when `passes.cutouts` is false; the test
  pins `MATTE_MODEL_DIR` to an empty temp dir so the assertion fails on any machine if reverted.
- **Date-free census**: `scripts_inventory._last_change` reads only `scripts/*.py`; a derived JSON sharing a stem is not
  a script. Updated `scripts/scripts_inventory.json` and kept `scripts_inventory.py` within its 466-line budget.
- **Fixtures own their branch**: `test_static_changed.make_repo` uses `git init -q -b main` (matches
  `test_base_refusal.py`), no dependence on the host's `init.defaultBranch`.

## 4. Dead ends, with their price

- First fix attempt raised `scripts/tests/test_scripts_inventory.py` and `scripts/tests/test_verify_changed.py` past
  their file/ceiling budgets; `size_pins --write` refused. Cost: ~5 minutes; resolved by adding the small census pin
  as `scripts/tests/test_scripts_inventory_last_change.py` and trimming the verify_changed test to 693/700 lines.
- First verify-changed CI-like run without `origin/main` failed the static doc-headings stage (not the bug); adding the
  ref matched what actions/checkout fetch-depth 0 creates. Cost: ~1 minute.
- First heavy verify-changed run had 20 failures in the selected suite from stale wall certificates and the uncommitted
  sabotage anchor at the then-current tip; the budget behaviour itself was proven (tests 594.5 s, inner TIMEOUT 1124 s,
  selected 268, exit 2 from test failures, not NOT MEASURED).

## 5. What I could not find

- No fixture path in the clean-tree test or product code that makes `land_precheck` fail on CI for any reason other than
  the date-bound `scripts_inventory` self-stem; the 98.6 s CI failure message matches the derived-pins rewrite.
- No model or corpus fixture in CI for `~/.cache/thedailytea/models`; the cheap-pass test must stay model-independent.

## 6. Where I waited

- Waited for the CI-like bounded `verify-changed --base 8b4a44baa` run (4 workers, isolated env): tests 594.5 s + static
  45.4 s = 661.8 s. This is under the carried budget (`TIMEOUT=1124` = 1200 - ceil(45.4) - 30), so the owner-tests cap is
  sufficient; no cap raise proposed.

## 7. What I would delete, and what I would keep

- Keep the one-env-name budget handoff (`TDTOBS_OWNER_TESTS_CAP`) between `land_check` and `verify_changed`; delete any
  temptation to raise `Makefile TIMEOUT ?= 600` for manual runs (unchanged).
- Keep the new small census pin file; do not fold it back into the budgeted `test_scripts_inventory.py`.

## 8. What I would tell the next lane, in three lines

1. The owner-tests wall is now carried into the selected pytest as `TIMEOUT=cap-static-30`; check the receipt's
   `static + tests` against 1200 s, not the Makefile default.
2. `land_precheck` clean-tree is date-sensitive through `scripts_inventory.json`; only `.py` scripts count in `_last_change`,
   and the pin must be re-derived after any script-line change.
3. CI has no models and Linux `git init` is `master`: pin fixtures with `-b main` and empty model dirs; never rely on
   the developer HOME.

## 9. Estimates (tagged)

- Owner-tests selected run on 4 workers: measured 594.5 s tests + 45.4 s static = 661.8 s (this machine, 20 failures from
  stale wall state; earlier CI run was killed at 600 s before our budget fix) — evidenced.
- Expected land-suite after walls refresh and anchors: green for the four fixed nodeids and their full files — evidenced
  by 30 passed full `test_land_precheck.py`, 148 passed owning files, and 4/4 CI-like/normal nodeids.
- Walls refresh cost ~220 s + one context-map/rederive pass — evidenced by `scripts/tip_stamps.json` (45.3 + 165.7 + 7.8 s).

## 10. Tools I did not use, and why

- `make find` — not_used (brief named files; direct reads faster)
- `make explain` — not_used
- `make cost` — not_used (bounded runs, explicit guards)
- `make verdict` — not_used (CI-like 4 nodeids + bounded verify-changed were the ordered proof)
- `make lanes` — not_used
- `make verify-full` — not_run (only documented fresh-clone / scoped simulations; HEAD says never in a lane)
