# ci-green-after-land76-1-pass2 — work log

**Wall clock:** 2026-12-18T10:07-05:00 (first fetch/ref check) → 2026-12-18T10:25-05:00 (this log)
**Tip at start:** 940c0568b (`lane/ci-green-after-land76-1`, floor 3b048f13b)   **Tip at end:** ba6ee5229 + this log + rederive
**Files touched:** 23 folded files (workflow, backend, harness, scripts, frontend fixtures/tests, docs) + STATE.md + this log + derived pins

## LOG

```jsonl
{"t": "2026-12-18T10:07:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin; git rev-parse origin/land/final5 lane/ci-green-after-land76-1 lane/ci-green-after-land75-1", "exit": 0, "why": "floor 3b048f13b already an ancestor of 940c0568b; merge up to date"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-green-after-land76-1-pass2 /tmp/wt-cig76p2 lane/ci-green-after-land76-1", "exit": 0, "why": "worktree at reviewed-clean branch (the brief spelling git cowworktree is a typo: subcommand is coworktree)"}
{"t": null, "stamp": "none", "cmd": "git diff 08386e4eb e839824cc -- <unique paths> | git apply --check", "exit": 0, "why": "lane75 net fixes apply cleanly to branch76 for every path except the 6 overlapping ones"}
{"t": null, "stamp": "none", "cmd": "uv run python -m app.curated.dev.skeleton && uv run python -m app.services.reader_plan --write", "exit": 0, "why": "regenerated lead.json / lead-reader.json byte-identical to lane75 (21378981b / 2419f744f)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_dev_skeleton.py backend/tests/test_reader_plan.py backend/tests/test_curated_desk_source.py backend/tests/test_formroute_seam.py backend/tests/test_reason_coverage.py backend/tests/test_ingest_accounting.py backend/tests/test_telemetry_defaults.py backend/tests/test_migration_graph.py -q", "exit": 1, "why": "52 passed, 1 failed: pre-existing floor red app.worker.pay_owed_for_paper gone from worker.py"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_worker_ingest_telemetry.py -q (clean lane76 worktree /tmp/wt-cig76)", "exit": 1, "why": "2 failed pre-existing floor reds: same stale monkeypatch target"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_defaults.py backend/tests/test_worker_ingest_telemetry.py scripts/tests/test_explain*.py scripts/tests/test_config_explain.py -q", "exit": 0, "why": "GREEN: 93 passed in 6.07s after retargeting 3 stubs to app.worker.pay_background"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_verify_jobs_browser.py harness/tests/test_verify_jobs.py scripts/tests/test_lanes*.py harness/tests/test_life*.py scripts/tests/test_land_train_derived_docs.py harness/tests/test_capacity_profile.py -q", "exit": 0, "why": "GREEN: 161 passed in 151.54s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_view.py -q", "exit": 0, "why": "34 passed, 1 skipped (dirty tree) in 140.95s"}
{"t": null, "stamp": "none", "cmd": "cd frontend && npx vitest --run src/lib/curated/wire-identity.render.test.ts", "exit": 0, "why": "3 passed"}
{"t": "2026-12-18T10:14:29-05:00", "stamp": "observed", "cmd": "git commit (folded fixes + STATE)", "exit": 0, "why": "9195acf63"}
{"t": null, "stamp": "none", "cmd": "NO_COLOR=1 uv run lint-imports --no-logo", "exit": 0, "why": "GREEN: Contracts: 14 kept, 0 broken, 1.05s (branch76 pyproject kept, no fe537e5e1 code move)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 3b048f13b", "exit": 0, "why": "GREEN: 24 changed files, 0 over budget, 0 over ceiling, 1.17s"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 3b048f13b", "exit": 0, "why": "GREEN: seam gate passed, 3 checks (curated, schema), 14.14s"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=3b048f13b", "exit": 1, "why": "first run RED: 23 unmarked comments added (lane75 prose comments violate check_comments); 17.95s"}
{"t": "2026-12-18T10:18:38-05:00", "stamp": "observed", "cmd": "git commit (why-marked comments)", "exit": 0, "why": "ba6ee5229"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=3b048f13b", "exit": 0, "why": "GREEN: static delta PASS, 0 over budget, 0 unmarked comments, 24 files, 11.36s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_telemetry_defaults.py harness/tests/test_capacity_profile.py scripts/tests/test_lanes.py harness/tests/test_life.py scripts/tests/test_land_train_derived_docs.py -q (+ vitest wire-identity)", "exit": 0, "why": "GREEN: 88 passed in 120.73s; vitest 3 passed"}
{"t": null, "stamp": "none", "cmd": "fresh clone /tmp/clone-cig76p2 at ba6ee5229: uv run pytest backend/tests/test_migration_graph.py -q", "exit": 0, "why": "2 passed in 0.10s"}
{"t": null, "stamp": "none", "cmd": "fresh clone: NO_COLOR=1 uv run lint-imports --no-logo", "exit": 0, "why": "Contracts: 14 kept, 0 broken (0.48s)"}
{"t": null, "stamp": "none", "cmd": "fresh clone: cd frontend && npm ci && npx vitest --run", "exit": 0, "why": "173 passed (173), 1671 passed (1671), 7.25s"}
{"t": null, "stamp": "none", "cmd": "fresh clone: PREVIEW_PORT=4273 FAKE_API_PORT=4280 npm run test:e2e:smoke", "exit": 0, "why": "12 passed in 14.8s (4180 occupied by another node process; alternate ports)"}
{"t": null, "stamp": "none", "cmd": "fresh clone: make log-lint", "exit": 0, "why": "GREEN: 0 red §10, 0 red LOG (0.93s)"}
{"t": null, "stamp": "none", "cmd": "fresh clone: uv run pytest <folded files> -q", "exit": 0, "why": "217 passed in 152.02s"}
{"t": null, "stamp": "none", "cmd": "fresh clone: uv run pytest scripts/tests/test_view.py -q", "exit": 0, "why": "34 passed, 1 skipped in 80.13s"}
```

## 1. Where I started, and why there

The reviewed-clean `lane/ci-green-after-land76-1` @ 940c0568b already carries the floor fixes for
migrations, frontend fixtures, e2e, log-lint and pyproject contracts; `lane/ci-green-after-land75-1`
@ e839824cc carries the remaining live CI reds (Chromium for verify-changed's `make tests-fe`
fallback, the `evidence/` namespace leak that reds two `test_lanes` cases, the telemetry scope copy,
capacity env, the reason-coverage allowlist, fixture drift, formroute/desk-source assertions, 180 s
test_view). The brief is the fold, and it is a hypothesis: its command spelling `git cowworktree`
is wrong (the wrapper is `git coworktree`), and its "verify-changed BASE=<floor> (scoped)" cannot
be green for the pass2 delta because 3b048f13b predates the flow/cuts→cut_tables rename in branch76
(316-file selection, lane76's recorded 600 s / 4000 MB observer cap); the scoped base for this fold
is 940c0568b.

## 2. The recon that paid, and the recon that did not

- **Paid:** `git log 08386e4eb..HEAD -- <fold targets>` showed only 6 of the 23 targets moved on
  branch76 (verify.yml, explain_setup_prerequisites, pyrefly_suppressions, two docs dates), so one
  path-filtered net diff of lane75 applied cleanly for the other 17 files and only three files
  needed hand edits.
- **Paid:** regenerating the fixtures with the engine instead of copying lane75's files produced
  byte-identical hashes (21378981b, 2419f744f), proving the drift was product-driven, not branch-specific.
- **Did not pay:** `git show --stat` of every lane75 commit — the net diff against its merge-base
  was the same information in one command; per-commit history only explained the dropped duplicates.

## 3. Decisions, and what decided them

- **Import-linter:** kept branch76's pyproject contract (`app.curated.fanout -> app.config` ignore)
  and dropped lane75's `fe537e5e1` code move; `lint-imports` is 14 kept / 0 broken in the worktree
  and in the fresh clone. The trial-merge error in review 75 ("No matches for ignored import") only
  appeared because the code move removed the edge the ignore names.
- **Reason allowlist:** removed all four ghosts — lane75's `arrangement.chosen`/`layout.settle_cycle`
  and review 75's `page_rows`/`placed_by_block` (emitters deleted by land-76) — and kept the
  `unmeasured` assertion in `test_ingest_accounting.py`.
- **Comments:** lane75 ran `static_delta` only; its prose comments fail `check_comments --changed`.
  Folded them as single-line `# why: … · <owner>` markers so `make verify-static-changed` is green.
- **Pre-existing floor reds:** three backend tests (test_telemetry_defaults, two in
  test_worker_ingest_telemetry) patch `app.worker.pay_owed_for_paper`, removed by land-76's picture
  budget split into `pay_background`/`pay_first_edition`; reproduced on a clean lane76 worktree and
  retargeted to `app.worker.pay_background` (2 lines). Cheap, deterministic, and the backend job
  would otherwise red on them.

## 4. Dead ends, with their price

- First `make verify-static-changed` red on 23 unmarked comments: 18 s, then one edit pass rewriting
  six comment blocks into why-markers.
- `npm run test:e2e:smoke` in the fresh clone refused in 0.5 s because port 4180 was held by another
  node process; reran with `PREVIEW_PORT=4273 FAKE_API_PORT=4280`, 12 passed in 14.8 s.

## 5. What I could not find

- No `harness-local/` in the fresh clone is expected (untracked); targeted proof runs used the CI
  workflow env (`TEST_DATABASE_URL=/SECRETS_KEY`) and did not need corpus files.
- `make verify-changed BASE=3b048f13b` cannot be scoped-green at this branch tip (316 files selected
  by the earlier rename); scoped proof uses `BASE=940c0568b`.

## 6. Where I waited

- `test_view.py` 140.95 s in the worktree, 80.13 s in the fresh clone; the 161-test harness/scripts
  group 151.54 s; the folded fresh-clone pytest group 152.02 s. Everything else was seconds.

## 7. What I would delete, and what I would keep

- Delete the toward-floor `make verify-changed BASE=3b048f13b` expectation for fold lanes: a fold's
  owning comparison is the branch it folds onto (940c0568b), not the floor the branch already differs from.
- Keep the engine-regenerated fixture drift test (`test_curated_dev_skeleton`) — it turned a 339-line
  golden diff into one command.

## 8. What I would tell the next lane, in three lines

1. `git coworktree add -b <lane> <path> <branch>` (not `cowworktree`); the worktree shares `harness-local`
   and `frontend/node_modules` from the source worktree.
2. After a fold, regenerate fixtures with `python -m app.curated.dev.skeleton` and
   `python -m app.services.reader_plan --write` from `backend/`; hashes identify drift instantly.
3. New comments must be `# why: <reason> · <owner>` markers or `make verify-static-changed` reds on
   every added line.

## 9. Honest numbers

- Worktree (ba6ee5229): backend targeted 52 passed first run + 1 pre-existing red; after stub fix 93
  passed (6.07 s); harness/scripts 161 passed (151.54 s); test_view 34 passed / 1 skipped (140.95 s);
  wire-identity vitest 3 passed; lint-imports 14 kept / 0 broken (1.05 s); check_sizes 24 files 0 over
  (1.17 s); seam exit 0 3 checks (14.14 s); verify-static-changed green 24 files (11.36 s).
- Fresh clone at ba6ee5229 (code tip; final delta is this work log + derived pins only): migration
  graph 2 passed (0.10 s); raw lint-imports 14 kept / 0 broken (0.48 s); vitest 1671 passed / 173
  files (7.25 s); e2e smoke 12 passed (14.8 s); log-lint 0 red (0.93 s); folded pytest 217 passed
  (152.02 s); test_view 34 passed / 1 skipped (80.13 s).
- `make verify-changed BASE=940c0568b` at the pre-rederive tip refused in 0.71 s on wall-signal
  (parameter-proofs, scenarios stale, owed to the fold's doc/test edits); re-derived at the final
  tree before the green scoped run.

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named every file and `git diff`/`git log` answered in tracked files.
- `make explain` — not_used: the brief named the gates and the review named the reds.
- `make cost` — not_used: all runs were bounded targeted selections; the only long one was test_view (140.95 s).
- `make verdict` — not_used: no lake run measured this tree; owning tests and scoped gates answered.
- `make lanes` — not_used: single lane in its own worktree; shared evidence only.
