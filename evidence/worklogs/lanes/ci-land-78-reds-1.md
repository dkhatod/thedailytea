# ci-land-78-reds-1 — fix the CI-only reds at land-78 `746ebe584`

**Wall clock:** 2026-12-18T23:21:01-05:00 → 2026-12-19T00:25:00-05:00
**Tip at start:** `746ebe584` (origin/land/final5, land-78)   **Tip at end:** final lane commit + this log

## LOG

```jsonl
{"t": "2026-12-18T23:21:01-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-land-78-reds-1 /tmp/wt-cl78 origin/land/final5", "exit": 0, "why": "floor 746ebe584"}
{"t": null, "stamp": "none", "cmd": "CI-like fresh clone /tmp/ci-cl78 (only land/final5; isolated HOME; GIT_CONFIG_NOSYSTEM=1; CI=true; TZ=UTC; TDTOBS_PROFILE=ci; migrated TEST_DATABASE_URL; npm ci; rg) pytest 4 nodeids", "exit": 1, "why": "reproduced all 4 reds before fix (see §3 tracebacks)"}
{"t": null, "stamp": "none", "cmd": "TZ=UTC clean-tree land_precheck repro: one re-derive re-wrote scripts/scripts_inventory.json", "exit": 1, "why": "root cause: _last_change dated scripts_inventory.json (same stem) as a script; its own commit made the pin stale"}
{"t": null, "stamp": "none", "cmd": "pytest quick owning files (normal worktree)", "exit": 0, "why": "148 passed in 293.60 s"}
{"t": null, "stamp": "none", "cmd": "pytest -n 4 --dist loadfile scripts/tests/test_land_precheck.py (normal worktree)", "exit": 0, "why": "30 passed in 196.49 s"}
{"t": null, "stamp": "none", "cmd": "CI-like 4 nodeids after fix (/tmp/ci-cl78 at 5d4e33a9d, TZ=UTC isolated env)", "exit": 0, "why": "4 passed in 85.93 s"}
{"t": null, "stamp": "none", "cmd": "normal worktree 4 nodeids after fix (at 5d4e33a9d)", "exit": 0, "why": "4 passed in 91.14 s"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=746ebe584", "exit": 0, "why": "green 16 files, comments 0 unmarked, sizes 0 over"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=746ebe584", "exit": 0, "why": "static_delta: PASS (new 0, pre-existing 0)"}
{"t": null, "stamp": "none", "cmd": "harness.py check --fail-on-seam --base 746ebe584", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "CI-like verify_changed.py --base 8b4a44baa (4 workers, TDTOBS_OWNER_TESTS_CAP=1200)", "exit": 2, "why": "selected 268/884, inner TIMEOUT=1124, static 45.4 + tests 594.5 = 661.8 s (2915 passed, 20 failed from stale wall stamps/anchor and one missing incident commit in the minimal clone; not NOT MEASURED, not a timeout)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=746ebe584 with default MEM=4000", "exit": 2, "why": "113 selected, test child exit 137 at 366 s, peak 4821 MB against guessed 4000 cap -> NOT MEASURED (recorded, MEM not edited)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=746ebe584 MEM=14000 TEST_DATABASE_URL=<disposable>", "exit": 0, "why": "green: selected 113/884, 1310 passed 1 skipped, static 15.0 + tests 478.6 = 497.9 s, peak 10463 MB, exit 0"}
{"t": null, "stamp": "none", "cmd": "make sabotage --only verify-changed-owner-tests-timeout --strict-coverage", "exit": 0, "why": "BITE: TIMEOUT=600 red, green restored"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh (at 1b142bc33 then 54e33f9cf)", "exit": 0, "why": "sabotage 75/75 BITE green, parameter-proofs 17/17 green, scenarios 49 cases green"}
{"t": null, "stamp": "none", "cmd": "scripts/rederive.py on clean tree", "exit": 0, "why": "every pin matches this tree; 0 of 4 walls stale"}
{"t": null, "stamp": "none", "cmd": "scripts/tip_audit.py --require-tip", "exit": 1, "why": "97/98 pass; only red is suite_green.json stale (the lander's receipt; lane does not run land-suite)"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "enforced 234 tracked logs, 0 red; §10 233 blocks, 0 unknown"}
```

## 1. Where I started, and why there

At `746ebe584` (land-78). Read the brief, `docs/harness/HEAD.md`, `.github/workflows/verify.yml`, `scripts/land_check.py`,
`scripts/verify_changed.py`, `Makefile`'s `tests` target, `scripts/tests_cmd.py`, and the four failing tests. Built a
CI-like fresh clone at `/tmp/ci-cl78`: `git init`, fetched the lane commit, no harness-local, isolated HOME
(`/tmp/ci-home`), `GIT_CONFIG_NOSYSTEM=1` (Linux default branch `master`), `CI=true`, `TZ=UTC`,
`TDTOBS_PROFILE=ci`, migrated `TEST_DATABASE_URL`, `npm ci` in frontend, `rg` on PATH. Later added
`origin/main` to match actions/checkout `fetch-depth: 0` for `verify-static-changed`'s doc-headings base.

## 2. The recon that paid, and the recon that did not

- Paid: running the exact 4 nodeids in the isolated clone reproduced all reds; the GitHub visibility artifact
  (`gh run download -R dkhatod/thedailytea 50432016101 -n test-visibility-50432016101-1`) gave
  `test_land_precheck.py:541` and the stuck-test trace at `_precheck`, and the `picture_slice` failure
  signature `assert 'model_absent' is None`.
- Paid: `TZ=UTC` clean-tree repro showed `derived-pins` rewriting `scripts/scripts_inventory.json`; reading
  `_last_change` found it mapped *any* top-level `scripts/*` file by stem, including the census JSON itself.
- Paid: `size_pins --write` refusal showed every changed file at/over its recorded line budget, so the
  product fixes stayed within the exact base counts and the census pin lives in a new <50-line file.
- Paid: `gh run view --log` only showed the land-suite summary; the observer keeps pytest output under the
  runner's temp dir, so exact failure messages came from the DuckDB signatures (200 chars) plus local repro.
- Did not pay: assuming the `OWNER_TESTS_CAP` step timeout alone fixed owner-tests; the selected `make tests`
  still killed itself at the Makefile's 600 s `TIMEOUT`.

## 3. Reproduction and root causes

**CI-like reproduction (method above), exact failures before fix:**
- `test_picture_slice.py::test_the_cheap_pass_leaves_the_cut_out_owed`: `AssertionError: assert 'model_absent' is None`
  (`stored.facts.get('cutout_absent') == 'model_absent'`; CI HOME has no `~/.cache/thedailytea/models`).
- `test_static_changed.py::test_a_nearer_merge_base_is_used_and_keeps_main_off_the_list`: `assert 2 == 0`
  (no upstream configured for this branch; `git init` on Linux made `master`, fixture tracked `branch.main`).
- `test_static_changed.py::test_no_claim_and_a_far_base_refuses_instead_of_widening`:
  `AssertionError: static-changed: refused, nothing was measured — NOT MEASURED: no upstream configured for this branch...`
- `test_land_precheck.py::test_a_clean_tree_is_green_on_all_seven_stages`: `land-precheck: derived-pins · exit 1 ·
  stale pin(s) rewritten (scripts/scripts_inventory.json)` after `_rederive`+commit, only when UTC date (Dec 19)
  differed from the base inventory's `last_change` (Dec 18).

**Root causes and fixes:**
1. `verify_changed`'s selected `make tests` had no `TIMEOUT`, so `Makefile TIMEOUT ?= 600` killed the child at
   600 s inside the 1200 s owner-tests step -> NOT MEASURED. `land_suite_config.OWNER_TESTS_CAP_ENV`
   (`TDTOBS_OWNER_TESTS_CAP`) is set by `land_check._step` on owner-tests; `verify_changed._selected_timeout`
   returns `cap - ceil(measured static seconds) - 30 s` and appends `TIMEOUT=<n>` to `make tests` only.
   Manual `make tests`/`verify-changed` keep 600 s. `MEM` left unchanged (4000) and recorded below.
2. `test_static_changed.make_repo` now does `git init -q -b main` (same as `test_base_refusal.py`).
3. `picture_passes._state_cutout` returns before `matte.choice` when `not passes.cutouts`, so a cheap pass
   never states `cutout_absent=model_absent`; `test_the_cheap_pass_leaves_the_cut_out_owed` pins an empty
   `MATTE_MODEL_DIR`.
4. `scripts_inventory._last_change` accepts only `scripts/[^/]+\.py` (not derived JSON sharing a stem);
   `scripts/scripts_inventory.json` re-derived; new pin `scripts/tests/test_scripts_inventory_last_change.py`.
5. `scripts/sabotage_catalogue_gates.py` anchor updated for the new argv block; new sabotage coverage row
   `verify-changed-owner-tests-timeout` (added to `sabotage_catalogue_edges.OVERFLOW_ENTRIES` to stay at
   the gates file's 700-line ceiling); walls refreshed.

## 4. Dead ends, with their price

- Adding tests to existing budgeted files (`test_scripts_inventory.py`, `test_verify_changed.py` over 700 ceiling)
  made `size_pins --write` refuse; cost ~10 minutes. Fix: new small census test file, trimmed verify_changed
  test to 693/700, product edits kept at 460/460 and 466/466.
- First `verify-static-changed` CI-like run without `origin/main` failed doc-headings (not the bug); adding
  `origin/main` matched actions/checkout fetch-depth 0; cost ~1 minute.
- First scoped `make verify-changed BASE=746ebe584` ran green tests but exit 2 NOT MEASURED for skipped DB tests with
  no `TEST_DATABASE_URL`; second with the disposable DB was killed by the default guessed `MEM=4000` at 366 s
  (peak 4821 MB). Third with `MEM=14000` passed: 1310 passed, 1 skipped, 497.9 s, peak 10463 MB.
- First walls-refresh recorded sabotage red because context-map was stale; fixed context map and re-refreshed
  (sabotage 75/75 BITE green).
- Heavy CI-like `verify_changed --base 8b4a44baa` (4 workers) proved budget transport: selected 268/884, inner
  `TIMEOUT=1124`, static 45.4 s + tests 594.5 s = 661.8 s (2915 passed, 20 failed due stale wall/anchor state at
  that intermediate commit and one cited incident commit absent from the minimal clone; not NOT MEASURED and not a
  timeout).

## 5. What I could not find

No CI fixture/model path; `~/.cache/thedailytea/models` is absent in CI and the test must be model-independent.
No way to make the land-precheck clean-tree fixture pass on a future date without fixing the census self-stem;
the date was the trigger, not the bug.

## 6. Where I waited

- Scoped `verify-changed BASE=746ebe584` with disposable DB and `MEM=14000`: 2 workers, 497.9 s wall (tests 478.6 s).
- CI-like bounded `verify-changed --base 8b4a44baa` with 4 workers: 661.8 s wall, inner budget 1124 s; no cap raise needed.

## 7. What I would delete, and what I would keep

- Keep `TDTOBS_OWNER_TESTS_CAP` as the one handoff env; do not change `Makefile TIMEOUT ?= 600`.
- Keep the new census pin file and the overflow sabotage row; do not raise `size_budgets` or compress code.
- Keep note in decisions.md that the owner-tests cap is carried into the child; fix MEM separately when the owner rules.

## 8. What I would tell the next lane, in three lines

1. `land_check` sets `TDTOBS_OWNER_TESTS_CAP=1200`; `verify_changed` passes `TIMEOUT=cap-static-30` to selected
   `make tests`; manual runs still get 600 s and CI measured 594.5 s tests (661.8 s total).
2. `scripts_inventory._last_change` reads only `.py`; re-derive pins after touching a top-level script; clean-tree
   precheck is date-independent now.
3. CI has no model files and Linux `git init` is `master`: pin fixtures with `-b main` and empty `MATTE_MODEL_DIR`.

## 9. Estimates (tagged)

- Owner-tests budget adequacy: measured tests 594.5 s + static 45.4 s = 661.8 s of 1200 s (38.6 s margin left by
  the 1124 s child budget) — evidenced.
- `MEM=4000` default kills repo-context selected runs (peak 4821 MB at 366 s; peak 10463 MB green at 14000) —
  evidenced; owner decision to raise the default, untouched here.
- Walls refresh ~209-256 s for sabotage + 57-80 s parameter-proofs + 7-9 s scenarios — evidenced by
tip_stamps.json at this tree.

## 10. Tools I did not use, and why

- `make find` — not_used (brief named files; direct reads faster)
- `make explain` — not_used
- `make cost` — not_used (bounded runs, explicit guards)
- `make verdict` — not_used (CI-like 4 nodeids + scoped verify-changed were the ordered proof)
- `make lanes` — not_used
- `make verify-full` — not_run (HEAD says never in a lane; only scoped/fresh-clone simulations)
