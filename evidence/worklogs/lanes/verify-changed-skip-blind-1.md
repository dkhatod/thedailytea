# verify-changed-skip-blind-1 — work log

**Wall clock:** 2026-12-18 ~02:57 (worktree created; `ls -la /tmp/wt-vcsb1` showed 02:57) → final commit.
**Tip at start:** 08386e4eb (`origin/land/final5`)   **Tip at end:** this branch's HEAD (code+tests+docs 042c3d37c; pins 704965cf1, fac7b0cd8, 0b288c415; walls 32108ae8a, 0f2b06572 and the final sabotage stamp at 0b288c415)
**Files touched:** `scripts/skip_guard.py` (new), `scripts/verify_changed.py`, `scripts/land_check.py`,
`scripts/tests/test_skip_guard.py` (new), `scripts/tests/test_verify_changed_selection.py`,
`scripts/tests/test_land_check.py`, `docs/harness/HOWTO-tooling.md`, rederived pins, `STATE.md`, this log.

## LOG
```jsonl
{"t": "~02:57", "stamp": "derived", "cmd": "git coworktree add -b lane/verify-changed-skip-blind-1 /tmp/wt-vcsb1 origin/land/final5", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "env -u TEST_DATABASE_URL uv run pytest scripts/tests/test_verify_changed_selection.py -q -k 'skipped_selected_file or partial_env_skip'", "exit": 1, "why": "red-first baseline: DB skip probe exited 0 green"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_skip_guard.py -q", "exit": 1, "why": "red-first: skip_guard module absent"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_skip_guard.py -q", "exit": 0, "why": "rule unit tests green"}
{"t": null, "stamp": "none", "cmd": "env -u TEST_DATABASE_URL uv run pytest scripts/tests/test_verify_changed_selection.py -q -k 'skipped_selected_file or partial_env_skip'", "exit": 0, "why": "gate skip tests green"}
{"t": null, "stamp": "none", "cmd": "python mutation of scripts/skip_guard.py (refusals disabled) + pytest -k 'skipped_selected_file or partial_env_skip'", "exit": 1, "why": "mutation red"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check.py scripts/tests/test_skip_guard.py -q", "exit": 0, "why": "land_check green"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_verify_changed.py -q", "exit": 0, "why": "existing gate tests green"}
{"t": null, "stamp": "none", "cmd": "env -u TEST_DATABASE_URL uv run pytest scripts/tests/test_verify_changed_selection.py -q", "exit": 0, "why": "selection tests green"}
{"t": "03:14", "stamp": "observed", "cmd": "git commit fix(verify-changed): skipped selected tests are NOT MEASURED, not green (rot #9)", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 08386e4eb", "exit": 0, "why": "sizes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "static delta"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "seam"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=08386e4eb", "exit": 0, "why": "static stage"}
{"t": "03:22", "stamp": "observed", "cmd": "uv run python scripts/rederive.py + git commit chore(pins): rederive at 042c3d37c", "exit": 0, "why": "pins"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "walls stale at 704965cf1"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 2, "why": "killed at 280 s (alarm) during make sabotage"}
{"t": "03:38", "stamp": "observed", "cmd": "make walls-refresh", "exit": 0, "why": "recorded sabotage red read (tree changed 1->0), scenarios green"}
{"t": "03:38", "stamp": "observed", "cmd": "env -u TEST_DATABASE_URL make verify-changed BASE=08386e4eb", "exit": 0, "why": "real run without env: green 350 passed, 1 skipped"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=08386e4eb (TEST_DATABASE_URL=vcsb1_real)", "exit": 0, "why": "real run with env: green 350 passed, 1 skipped"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "only lander's suite receipt red"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (at 32108ae8a)", "exit": 0, "why": "sabotage green 64/64 BITE, 0 walls stale at 0f2b06572"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_verify_changed.py scripts/tests/test_verify_changed_selection.py scripts/tests/test_skip_guard.py scripts/tests/test_land_check.py -q", "exit": 0, "why": "owning tests final"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py --verbose", "exit": 1, "why": "own log 0 defects; whole-tree exit 1 is pre-existing verify-changed-plugin-edges-1.md §10"}
```

## 1. Where I started, and why there
Floor origin/land/final5 @ 08386e4eb in /tmp/wt-vcsb1. Read the brief, SELF-IMPROVE rot #9,
`reviews/edition-api-leak-1.json`, then `scripts/verify_changed.py`, `scripts/land_check.py`,
`scripts/tests/test_verify_changed*.py`, `scripts/tests_cmd.py`, `backend/tests/conftest.py`,
and the visibility lake reader/plugin (`pytest_plugin.py`, `lake_ingest.py`, `schema.py`).

## 2. The recon that paid, and the recon that did not
- **Paid:** querying the shared visibility lake for skip reasons: 7 110 skips of
  `no TEST_DATABASE_URL (set it to a disposable Postgres)` and 5 395 whole-file-skipped file-runs
  from that reason — the rot is not rare. Reading `pytest_plugin.py`/`lake_ingest.py` showed
  `test_results` already stores per-test `outcome`, `reason_code` and `skip_reason`, and
  `observe run` publishes its `run_id` to `TDTOBS_RUN_ID_OUT`, so the gate can audit the run
  it *performed* without parsing a summary line or adding pytest flags.
- **Paid:** checking the observer's own verdict on an all-skipped run: it calls the run
  `indeterminate` (exit 2) when nothing passed/failed, so the red-first selection needs one
  passing probe beside the guarded DB file — which is exactly the real finding (44 passed / 20
  skipped, 19 of one file skipped).
- **Did not pay:** reading docs from the main checkout `/Users/dkat/Documents/cs/tea-pgstack`
  while it was being worked on another branch — its `HOWTO-tooling.md` was a different 66-line
  copy; re-read the worktree's 219-line page. Price: ~6 wasted reads.
- **Paid:** `git show 60a14074e:scripts/edition_reel/tests/private_material.py` — the
  `requires_private_material` reasons live only on unlanded `lane/fresh-clone-corpus-red-1`,
  not on final5; encoded their exact wording in the allowlist.

## 3. Decisions, and what decided them
- **One owner, `scripts/skip_guard.py`:** data-only classifier + refusal sentence builder.
  `verify_changed.py` feeds it the observed run's lake rows; `land_check.py` feeds it junit
  `<skipped message>` for land-suite. Second caller named today: land-suite.
- **The rule (narrow):** (1) xfail never refuses and is not counted skipped; (2) any skip reason
  naming an env var (`[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+`, e.g. TEST_DATABASE_URL/DATABASE_URL)
  refuses — one test or all, because the owning test did not run; (3) a selected file whose every
  test skipped refuses unless every reason is a private-material guard (explicit marker allowlist:
  the `private_material.py` `the private material/corpus is not here`, `the corpus has no day`,
  `the showcase definition/corpus day is not here` plus existing tree phrases `private corpus`,
  `measured corpus`, `captured corpus`, `open corpus`, `nightly corpus`, `corpus day`,
  `harness-local/`, `the live day`, `AniList label file`, `the reel is not here`); (4) a selected
  file with no test-result rows refuses; (5) partial non-env, non-private skips (e.g.
  `test_view.py`'s dirty-wall baseline) are counted and reported, not refused.
- **Lake rows, not stdout:** `_run_rows` reads `test_results` by the run id the gate already
  captures; when no observed run exists (fake runner, frontend target) the receipt says
  `skips not measured` instead of inventing a zero. A read failure with a run id refuses.
- **Receipt line reports counts:** `350 passed, 0 failed, 1 skipped` (or `skips not measured`);
  refusal is `verify-changed: exit 2 — NOT MEASURED: <sentence naming file, reason, env>` and
  no plan is printed (a refused selection is not a measured pass).
- **land_call audit:** owner-tests already propagates verify-changed's exit; `_summary` now
  matches `^verify-changed: exit 2 — NOT MEASURED` so the line shown is the refusal, not a green
  counts line. land-suite now refuses (exit 2, no receipt) when a junit `<skipped>` message names
  an env var; private-material skips and counts-only junit stay green with the skipped count in
  the receipt. verify-static-changed has no pytest child (linters only; nothing to skip).

## 4. Dead ends, with their price
- **Single all-skipped probe as baseline:** observer returned 2 (`observation_is_not_green`), so
  today's gate was not green; fixed the proof by selecting a passing probe beside the DB probe
  (the real finding's shape). Price ~4 test runs (~12 s).
- **Killed `rederive`/`tip_stamps --refresh` mid-`make sabotage`:** the sabotage wall mutates
  files and restores them; killing it left `harness/bin/tdt_test_visibility/reason_codes.py`
  dirty and a later tip-audit anchor red. Restored with `git checkout --` (never stash); cost
  one wasted wall run. Lesson: give sabotage ≥500 s and never alarm-kill it.
- **Wall refresh under load:** sabotage red read 432.6 s (64/64 BITE, tree changed 1→0) and
  green re-read 248.8 s (64/64 BITE, 0→0); both recorded at their tree, 0 stale at 0f2b06572.

## 5. What I could not find
`scripts/edition_reel/tests/private_material.py` does not exist on final5 (only in
`lane/fresh-clone-corpus-red-1`); no explicit "missing dependency" marker convention exists in
the tree, so the whole-file rule covers missing model runtimes and the allowlist names the
private-material phrases the tree actually uses.

## 6. Where I waited
Real `make verify-changed BASE=08386e4eb`: 372.3 s (no env) and 414.0 s (TEST_DATABASE_URL),
each selecting 27 files / 351 tests under concurrent lane load; walls refresh 432.6 s + 248.8 s;
two `rederive` runs exceeded 120 s and one was killed at 280 s while sabotage ran; no queue waits.

## 7. What I would delete, and what I would keep
Deleted before commit: `scripts/_verify_changed_before_tmp.py` (the before/after proof loader;
kept out of the tree). Keep: `scripts/skip_guard.py` as the single owner of the rule and
sentence; `_run_rows` in `verify_changed.py` reusing the existing run-id pointer rather than a
second stdout parser. Delete later: the duplicated corpus skip phrases once the
`private_material.py` helpers land on final5 and callers use them.

## 8. What I would tell the next lane, in three lines
1. `make verify-changed` now prints passed/failed/skipped in its receipt and exits 2 NOT
   MEASURED naming file+reason+env for env skips and unexplained whole-file skips; set
   TEST_DATABASE_URL (a disposable DB) to make the DB tests run.
2. New whole-file skips for absent private material must name one of `skip_guard.py`'s markers
   (or use the `private_material` helper); another reason will be NOT MEASURED by design.
3. The observer rejects an all-skipped observed run as indeterminate by itself; a red-first
   gate proof needs a passing test beside the guarded file, and never alarm-kill `make sabotage`.

## 9. Honest numbers
- Rule before/after proof on real `backend/tests/test_edition_api.py` + `test_skip_guard.py`
  without TEST_DATABASE_URL: BEFORE exit 0 `green` with `10 passed, 0 failed, 19 skipped`;
  AFTER exit 2 `NOT MEASURED` naming `test_edition_api.py (19 tests)`, the skip reason and
  `TEST_DATABASE_URL` (evidenced: `evidence/lanes/verify-changed-skip-blind-1/vcsb-before-after.txt`).
- Mutation (refusals disabled in `skip_guard`): 3 tests red including db-skip exiting 0 green;
  restored; 5/5 green (evidenced: `vcsb-mut.txt`).
- Real `make verify-changed BASE=08386e4eb`: no env exit 0 green `350 passed, 0 failed, 1 skipped`
  in 372.3 s; with `TEST_DATABASE_URL=vcsb1_real` exit 0 green `350 passed, 0 failed, 1 skipped`
  in 414.0 s; the one skip is `test_view.py::test_walls_clean_page_equals_the_recorded_baseline`
  (`tree is dirty or a wall certificate is stale`), partial and non-env, so allowed; neither
  selection contains a DB-file test (the DB-file proof is the rule before/after above).
- Owning tests: `test_skip_guard.py` 10 passed (0.55 s), `test_verify_changed.py` 24 passed
  (1.53 s), `test_verify_changed_selection.py` 9 passed (26.5 s), `test_land_check.py` 33
  together with skip_guard (3.84 s); final combined run at the tip (evidenced: LOG row).
- `check_sizes --changed 08386e4eb`: 6 changed files, 0 over budget, 0 over ceiling (code
  commit); `static_delta --base 08386e4eb`: PASS (0 introduced); seam exit 0; verify-static-changed
  green for 6 files; `rederive` clean at 0f2b06572 (0 of 4 walls to re-read).
- `tip-audit --require-tip` at 0f2b06572: 1 red, the lander's stale `evidence/suite_green.json`
  receipt (expected; land-suite is the lander's); sabotage/scenarios/parameter-proofs/parity
  certificates ok, 0 stale.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — wrong_shape (ran once for `verify-changed`; returned the selection-cost concept, not the skip rule — the rule was read from source and the lake)
- `make explain` — not_used (the brief named the files; behaviour verified by the red-first tests)
- `make cost` — not_used (the `make tests` cap line priced both real runs; no separate price call)
- `make verdict` — not_run (no merge question; the lane has no claim file)
- `make lanes` — not_used (the lane owns its own worktree)
- `make reds` — not_run (the two red gates were explained by `tip-audit` and the focused tests)
