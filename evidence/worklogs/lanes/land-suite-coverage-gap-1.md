# land-suite-coverage-gap-1 — work log

**Wall clock:** 2026-12-18T12:21:42-05:00 → (open)   **Commands:** many (see LOG)   **Guarded seconds:** unknown
**Tip at start:** 8b4a44baa   **Tip at end:** (see final commit)   **Files touched:** land_suite_config, land_check, land_rows, known_reds, land_train doc, explain/escape docs, verify.yml, Makefile, LANDING/decisions/testing-and-deployment, tests

## LOG

```jsonl
{"t": "2026-12-18T12:21:42-05:00", "stamp": "observed", "cmd": "make lane-start LANE=land-suite-coverage-gap-1", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/land-suite-coverage-gap-1 /tmp/wt-lscg1 origin/land/final5", "exit": 0, "why": "lane worktree (the brief spells it cowworktree; git has coworktree)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests -q -n 4 --dist loadfile -p no:randomly (fresh clone /tmp/lscg1-clone at floor)", "exit": 0, "why": "measure: scripts/tests 2411 passed, 6 skipped, 718 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests harness/tests -q -m 'not slow' -n 4 (fresh clone, no DB)", "exit": 1, "why": "measure: 5756 passed, 18 failed, 245 skipped, 256 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests harness/tests -q -m 'not slow' -n 4 (fresh clone, TEST_DATABASE_URL migrated)", "exit": 1, "why": "measure: 5775 passed, 18 failed, 226 skipped, 4 xfailed, 239 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests harness/tests -q -m slow -n 4 (fresh clone, TEST_DATABASE_URL migrated)", "exit": 1, "why": "measure: 793 passed, 18 failed, 45 skipped, 1 error, 117 s"}
{"t": null, "stamp": "none", "cmd": "gh run view 50339049183 --json jobs / --job 155286388073 --log", "exit": 0, "why": "CI floor: land-suite job 702 s pytest, exit 1; log names no red nodeids"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_suite_scope.py -q (before implementation)", "exit": 1, "why": "red-first: 2 failed (suite_argv + suite_green scope), 1 passed"}
{"t": null, "stamp": "none", "cmd": "scratch tree /tmp/lscg1-scratch-proof: new land_check.run_suite on three-dir passing tests", "exit": 0, "why": "clean tree green: 3 passed in 1.8 s, receipt scope names three dirs"}
{"t": null, "stamp": "none", "cmd": "scratch tree: add backend/tests/test_probe_red.py and rerun new land_check.run_suite", "exit": 1, "why": "red-first: gate names backend/tests/test_probe_red.py::test_deliberately_red_backend_probe, writes no receipt"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_suite_scope.py scripts/tests/test_land_check.py scripts/tests/test_land_check_workers.py scripts/tests/test_land_check_red.py scripts/tests/test_known_reds.py -q", "exit": 0, "why": "owning tests: 36 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_train_tree.py scripts/tests/test_land_train_refusals.py scripts/tests/test_land_train_derived_docs.py -q", "exit": 0, "why": "land-train tests: 29 passed in 107 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_verify_jobs.py harness/tests/test_ci_names_the_size_gate.py scripts/tests/test_skip_guard.py -q", "exit": 0, "why": "workflow/skip_guard tests: 23 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_explain_setup_steps.py -q", "exit": 0, "why": "land-suite setup prerequisites declared: 1 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree, 00eb41a9a)", "exit": 0, "why": "report unchanged; walls-refresh re-read 4 walls in 363 s (sabotage 66/69 red 3 BASELINE RED, others green)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 8b4a44baa (first run at 637e2272b)", "exit": 2, "why": "static red twice (E501 in touched land_train, 4 unmarked comments); then 3 tests failed: scripts_inventory drift + setup prerequisites"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write && uv run python scripts/check_comments.py --changed 8b4a44baa", "exit": 0, "why": "static gates fixed: context-map 667 docs, 0 unmarked comments"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 8b4a44baa (final at cac9ca379)", "exit": 0, "why": "green: 779 passed, 0 failed, 1 skipped; static 23.9 s + tests 541.5 s = 571.4 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/scripts_inventory.py --check && scripts/context_map.py --check && scripts/adr_index.py --check && scripts/concepts.py --check", "exit": 0, "why": "derived pins green at final commit"}
```

## 1. Where I started, and why there

The brief named the files (`scripts/land_suite_config.py`, `scripts/land_check.py`, `verify.yml`, `LANDING.md`, `SELF-IMPROVE.md`). I checked which existed at floor `8b4a44baa`: `scripts/land_suite_config.py` and `scripts/land_check.py` exist; `MILESTONES.md` does not exist anywhere in the tree (`git ls-files | grep -i milestone` is empty) and `evidence/worklogs/lanes/backend-freshclone-7-reds-1.md` is absent from the worktree (only its brief and log sit in the shared checkout). The brief's `git cowworktree` spelling is wrong; the binary is `git coworktree`. Also found: `STATE.md` is tracked at floor (from `small-guards-1`), contradicting HEAD's "never tracked"; I left it untouched and wrote this lane's state to `/tmp/wt-lscg1-STATE.md`.

## 2. The recon that paid, and the recon that did not

Paid: reading `scripts/land_suite_config.py` (96 lines) showed the one default `tests="scripts/tests"`; `scripts/land_check.py` showed `run_suite` writes 11 receipt keys and `suite_green` checks only digest/dirty/counts, so a scripts-only receipt passed tip-audit. Reading `verify.yml` showed the land-suite job has no Postgres service, no node, and a 25 min timeout while the backend job creates `dailytea_test` + migrates + `npm ci`. Running the three pieces in a fresh clone gave real numbers instead of guesses. Did not pay: attempting `git ls-remote`/docs for `MILESTONES.md` (absent); probing the CI log for red nodeids (the observer folds child output, so the CI log names none — I added a lake `test_results` read on red so the gate names them).

## 3. Decisions, and what decided them

Chosen shape (a): `make land-suite` runs the whole Python suite (`scripts/tests`, `backend/tests`, `harness/tests`) and the receipt carries `scope = SUITE_PATHS`; `suite_green` refuses a narrower scope. Why: measured whole-suite cost is ~18 min of pytest at 4 workers (718 s scripts + 239 s backend/harness fast with TEST_DATABASE_URL + 117 s slow), and the CI scripts job measured 702 s, so the whole suite + Postgres/migrations/npm ci fits the existing 25-minute land-suite job with ~4–5 min margin. Requirements that follow honestly: `TEST_DATABASE_URL` + migrated test DB (without it DB tests skip naming `TEST_DATABASE_URL` and skip_guard refuses exit 2 with no receipt — never weakened), and `frontend/node_modules` for harness/tests' real-vitest cases; the CI land-suite job now provisions both. `known_reds` keeps `tests="scripts/tests"` because its frozen list is a scripts/tests ratchet. Rejected shape (b): a qualified scripts receipt plus a second backend/harness receipt costs the same time/prerequisites and creates two contracts and two fail states; rejected `-m "not slow"`: slow holds 18 reds at floor and leaving them out would repeat the same hidden-scope defect under a smaller name.

## 4. Dead ends, with their price

- The floor is already red in backend/harness: 18 fast (`-m "not slow"`) and 18 slow failures + 1 error in a fresh clone at `8b4a44baa` (e.g. `test_telemetry_defaults` patches `app.worker.pay_owed_for_paper` which no longer exists; slow DB tests reference dropped `profiles.composer`/`layout`). That is the rot's evidence and another lane's fix; it means the new whole-suite receipt cannot be green at this floor today — the old receipt hid these 36 reds. Cost: I could not produce a real floor-lane green receipt; the clean-tree green proof is the bounded scratch tree (1.8 s) plus the real-observer fixture (6 tests, three dirs).
- A single pytest invocation over all three dirs works at collection (9295 tests) and small selection, but duplicate basenames across dirs without packages would collide (the fixture hit `import file mismatch` for three `test_ok.py`; the real tree has `__init__.py` in backend/harness and no duplicate basenames, and the fixture now uses unique names).
- Machine load was 50–110 during measurements because other lanes ran full suites concurrently; all fresh-clone timings carry that caveat, but CI's 702 s `scripts/tests` matches our 718 s 4-worker clone.

## 5. What I could not find

`MILESTONES.md` (the brief's "A") does not exist at the floor; `evidence/worklogs/lanes/backend-freshclone-7-reds-1.md` is not in the worktree or shared evidence worklogs (only `briefs/backend-freshclone-7-reds-1.md` and its log exist). The CI land-suite failure at floor (pytest exit 1 after 702 s) names no failing nodeid anywhere in the job log; its cause was not recoverable from the log.

## 6. Where I waited

Waiting for fresh-clone suites to finish under other lanes' load: scripts/tests 718 s, fast-with-DB 239 s, slow 117 s, land_train tests 107 s, verify-changed 622 s (first run). `scripts/rederive.py` at 00eb41a9a re-read all four walls (363 s: sabotage 239.3 s red 66/69 with 3 BASELINE RED, parameter-proofs 72.9 s green, scenarios 8.7 s green, parity 11.2 s green); the 3 baseline reds are consistent with the three `make verify-static-changed BASE=HEAD` gates being red before the context-map regeneration and comment mark that followed, and the tree was not re-read after those fixes. The new worklog is a scenarios input (rot #3/`worklog-census-decouple-1` still READY), so the wall was refreshed again after the worklog edit.

## 7. What I would delete, and what I would keep

The old receipt shape's implicit promise (`suite_green` meaning scripts/tests) — deleted by `scope` + the `suite_green` scope guard. Keep `SUITE_PATHS` as the one owner of the suite's directories; keep the skip_guard refusal untouched (a DB-less land-suite refuses instead of silently skipping). I would not keep a second receipt for backend/harness: it adds surface without changing what the lander must run.

## 8. What I would tell the next lane, in three lines

- If you touch land-suite: the receipt scope is `land_suite_config.SUITE_PATHS`, and `make land-suite` now needs `TEST_DATABASE_URL` + migrated test DB and `frontend/node_modules`; without the DB it refuses exit 2 NOT MEASURED.
- At floor `8b4a44baa` the fresh-clone `backend/tests`/`harness/tests` fast suite has 18 reds and the slow suite 18 reds + 1 error — they are pre-existing and are exactly what the new receipt catches; run them in a fresh clone with 4 workers to reproduce.
- `MILESTONES.md` is absent and `STATE.md` is tracked at floor (left untouched); the CI land-suite job now has Postgres 17 + migrations + npm ci and keeps 25 min (measured ~18 min pytest).

## 9. Honest numbers

- scripts/tests fresh clone 4 workers: 718 s (2411 passed, 6 skipped, 0 failed) — evidenced (M1 log).
- backend/harness `-m "not slow"` fresh clone 4 workers: 256 s no DB (18 failed, 5756 passed, 245 skipped); 239 s with migrated TEST_DATABASE_URL (18 failed, 5775 passed, 226 skipped, 4 xfailed) — evidenced.
- backend/harness `-m slow` fresh clone 4 workers with migrated DB: 117 s (18 failed, 793 passed, 45 skipped, 1 error) — evidenced.
- CI land-suite job at floor: 702 s pytest, exit 1 — evidenced (gh run 50339049183).
- Scratch clean tree new gate: 1.8 s for 3 tests across all three dirs; red probe caught in <2 s — evidenced.
- Local whole-suite at default laptop-shared 2 workers: unevidenced estimate ~25–28 min (old scripts receipt alone was 942 s at 2 workers).
- verify-changed first run at 637e2272b: 776 passed, 3 failed, 1 skipped in 589 s after two static reds (pre-existing E501 in touched land_train; 4 unmarked comments in land_suite_config) and a stale context-map; the 3 failures were scripts_inventory line-count drift and the land-suite setup prerequisites allowlist (all three fixed in the final commits).
- verify-changed FINAL at cac9ca379: green — 779 passed, 0 failed, 1 skipped; static 23.9 s + tests 541.5 s = 571.4 s (selected 57 of 881 test files, 8 changed test files run themselves).
- Derived pins at FINAL: scripts_inventory/context_map/adr_index/concepts/check_comments all green; rederive.py ran green at dff1b0ad5 before the final context-map+stamp commits; tip-audit 91/92 with the only red = stale suite receipt (lander earns it), 0 of 4 walls stale.
- Walls refresh at 00eb41a9a: 363 s elapsed for 4 walls (sabotage 239.3 s red 66/69, 3 BASELINE RED; parameter-proofs 72.9 s green; scenarios 8.7 s green; parity 11.2 s green) — evidenced by /tmp/lscg1-rederive2.log.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_known (grepped the repo directly; a briefing defect)
- `make explain` — not_used (read the land-suite entry in `explain_non_gates_lane.py` directly)
- `make cost` — not_run (bounded fresh-clone measurements were the brief's ask; no budget cap changed)
- `make verdict` — not_used (the reds were attributed in a fresh clone at the floor; no merge question)
- `make lanes` — not_used (lane owned its own worktree; no contested file)
