# test-land-precheck-setup-1 — work log

Lane `lane/test-land-precheck-setup-1` off land tip `2b8bd7be0`, worktree `/private/tmp/wt-prechecksetup`. Test-only; no push/merge, no full suite.

**Wall clock:** 2026-12-20T19:29:22-05:00 → 2026-12-20T19:45:00-05:00 (~16 min)   **Commands:** 18   **Guarded seconds:** none (focused timings only; shared host load)
**Tip at start:** 2b8bd7be0   **Tip at end:** lane commit on 2b8bd7be0   **Files touched:** 1 test file + this log (+ lane-finish derived pins/map)

## LOG

```jsonl
{"t": "2026-12-20T19:29:22-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~19:29", "stamp": "derived", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -p tdt_timing_plugin (baseline, 32 tests)", "exit": 0, "why": "baseline 339.95 s instrumented (371.87 s uninstrumented); real-case setup 22.53 s = 6.7% of file; worktree add 6.211 s, uv sync 4.808 s, remove 9.944 s, branch delete 0.287 s, commit 1.279 s; precheck 283.808 s, rederive 31.924 s"}
{"t": "~19:35", "stamp": "derived", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k share_one_synced_tree", "exit": 1, "why": "red first: fixture 'scratch_pool' not found before the shared-pool edit"}
{"t": "~19:36", "stamp": "derived", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -k share_one_synced_tree", "exit": 0, "why": "green: 1 passed in 5.58 s; shared path, fresh branch/state, branch cleanup, <=1 sync"}
{"t": "~19:36", "stamp": "derived", "cmd": "edit scripts/tests/test_land_precheck.py: ScratchPool + module scratch_pool fixture; 6 scratch cases use scratch_pool.case", "exit": 0, "why": "one worker-local detached worktree + uv sync, fresh branch + reset/clean/detach per case, remove worktree at module end"}
{"t": "~19:42", "stamp": "derived", "cmd": "uv run python -m pytest scripts/tests/test_land_precheck.py -q -p tdt_timing_plugin (after, 33 tests)", "exit": 0, "why": "33 passed in 340.60 s; setup+reset 4.71 s (counts: uv sync 1, worktree add 1); real-case wall 336.26 s vs 338.39 s baseline (host noise); 0 leaks"}
{"t": "~19:44", "stamp": "derived", "cmd": "uv run python -m pytest test_land_precheck.py::test_an_expired... test_land_precheck.py::test_an_e501... -q; then pytest -q -k share_one_synced_tree", "exit": 0, "why": "reversed-order 2 passed in 11.83 s; isolated regression 1 passed in 7.30 s; no shared worktree/branch left"}
{"t": "~19:45", "stamp": "derived", "cmd": "uv run python -m ruff check/format --check; pyrefly check; scripts/check_comments.py --changed 2b8bd7be; scripts/check_sizes.py --changed 2b8bd7be", "exit": 0, "why": "all green; comments 0 unmarked added; test file 689/700 lines, 0 over budget/ceiling"}
```

## Ambition and reframe

**Reframe:** the target is not "make the precheck tests faster" but "stop repaying per-case scaffolding for a fact (the synced worktree environment) that is constant across a worker's cases." **Altitude:** setup is measured first; share only the synced tree per worker, keep every real seven-stage subprocess, mutation case and assertion unchanged. **Depth:** phase-level timing (worktree add / uv sync / remove / commit / precheck / rederive) and per-case walls on real trees; setup is 70–86% of the fast red cases but 1.6% of the clean case and 6.7% of the whole file, so setup −30% is reachable while file −10% cannot come from setup alone. **Range:** test-fixture factoring (separate setup from call) and git worktree state isolation (fresh branch, reset/clean, branch delete). **Hard target:** setup ≥30% lower at equal assertions; measured setup ≈72–75% lower, full-file wall neutral within shared-host noise. **Limits:** host load variance moved heavy precheck cases by ±5%; no full-suite rerun, no push/merge.

## 1. Where I started, and why there

Read the brief, AGENTS.md, AGENT-SKILLS, the perf scout plan, `scripts/tests/test_land_precheck.py` and `scripts/land_precheck.py`. The brief's base `2b8bd7be0` is an ancestor of `/private/tmp/wt-land79` HEAD `684156bc7` (r11 merges ahead); `git diff 2b8bd7be..684156bc7 -- scripts/tests/test_land_precheck.py scripts/land_precheck.py` was empty, so I used the brief's exact base.

## 2. The recon that paid, and the recon that did not

Paid: instrumenting the existing helpers with a pytest plugin writing JSONL to a file (pytest captures hook prints) — baseline 32 tests 339.95 s, real-case setup 22.53 s (6.7%), and the fast cases `e501` 4.727 s / setup 4.046 s and `fresh` 6.359 s / setup 4.481 s showed setup dominates red-tree cases. Did not pay: expecting the clean case to be setup-dominated — its 201.92 s wall is rederive 31.924 s + precheck 166.819 s; assuming full-file wall would show −10% — setup is only 6.7% of the file and the matched after run's precheck varied with host load.

## 3. Decisions, and what decided them

- **One `ScratchPool` per worker via module fixture, one synced worktree, fresh branch/state per case.** The tree path stays fixed so its `.venv` editable install remains valid; every case gets `checkout --force -b lpm-scratch-<name>-<pid> <base>` and `finally` resets hard, cleans `-ffd` (keeps ignored `.venv`), detaches, deletes the branch. `close()` removes the worktree and any pending branches. Cost to reverse: one test-file revert.
- **Keep all existing assertions and real precheck subprocesses**; only the setup helper and call sites changed, plus one regression test proving reuse, fresh state and cleanup.
- **Base `2b8bd7be0`** as the brief named despite wt-land79 HEAD advancing; code difference for the touched files is empty.

## 4. Dead ends, with their price

The first red run was a missing-fixture setup error (expected missing API, exit 1 in 0.15 s), not an assertion failure; the implemented test then passed and the full file stayed green. No risky dead end; I did not try to chase full-file −10% because baseline phase math caps setup savings at 6.7% of the file.

## 5. What I could not find

A noise-free full-file A/B on this shared host: baseline repeated at 371.87 s and 339.95 s (`±9%`), and the after run's precheck/rederive rose 283.8→296.4 s while setup fell ~72%. A tool that pins precheck wall to CPU/load or reports host load with the receipt would make the end-to-end delta readable.

## 6. Where I waited

Baseline/full runs: 6 m 11 s, 5 m 39 s, 5 m 40 s; clean case precheck 166.8–172.0 s + rederive 31.9–34.8 s; pin 45.9–53.0 s; concurrent land-suite/backend lanes shared the host.

## 7. What I would delete, and what I would keep

Delete the old per-case `git worktree add` + `uv sync` + `worktree remove` setup (done). Keep the real scratch-tree test cases and the new regression test; the shared tree still runs the real precheck, not a mock.

## 8. What I would tell the next lane, in three lines

Measure setup phases before touching fixtures; this file's setup is 6.7% of wall but 70–86% of its fast red cases. Keep the shared worktree path fixed so its `.venv` stays valid, and reset/clean/detach/delete the branch per case or state leaks. Write timing rows to a file from a pytest plugin; pytest captures hook prints.

## 9. Honest numbers

- **TDD:** red `pytest -q -k share_one_synced_tree` exit 1 (fixture `scratch_pool` not found); green same command exit 0, 1 passed in 5.58 s.
- **Baseline (32 tests):** 339.95 s instrumented (371.87 s uninstrumented); real-case setup 22.53 s = 6.7% of 339.77 s rows; counts/time: worktree add 6.211 s, uv sync 4.808 s, worktree remove 9.944 s, branch delete 0.287 s, commit 1.279 s; precheck 283.808 s, rederive 31.924 s.
- **After (33 tests):** 340.60 s full file; real-case wall 336.26 s vs 338.39 s (excluding new regression test); setup 4.71 s captured + ~1.5 s fixture close remove ≈ 6.2 s (≈72% lower; ≈75% on the 6 matched real cases), counts `uv_sync=1`, `worktree_add=1`; per-case setup+reset 0.21–2.42 s vs 2.70–4.48 s. Fast contrast: `e501` 4.727→2.953 s, `fresh` 6.359→1.848 s. Full-file -10% not observed/not reachable from setup alone; setup -30% target exceeded.
- **Controls:** reversed order `fresh`, `e501` 2 passed in 11.83 s; isolated regression 1 passed in 7.30 s; no `scratch-tree` worktree or `lpm-scratch-share-*` branch leaked.
- **Checks:** ruff check/format pass; pyrefly 0 errors; comments --changed 0 unmarked; sizes --changed 1 file 689/700 lines, 0 over budget/ceiling. `make lane-finish` ran after commit (receipt in final report).
- **Friction:** brief named 2b8bd7be as current land tip while wt-land79 HEAD was 684156bc7; smallest fix resolve tip at dispatch.
- **Limits:** test-only; no full suite, no push/merge; one host shared with other lanes; reversed control on fast cases only, not the 3.4-minute clean case.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — `not_used`: the brief named the test file and helpers; read them directly.
- `make explain` — `not_used`: the gate behavior was read from `land_precheck.py` and the test file.
- `make cost` — `not_run`: no budget was changed and no heavy tool was priced.
- `make verdict` — `not_run`: focused test-only timings; no wide gate or inherited red to attribute.
- `make land-suite` / `verify-fast` / `verify-full` — `not_run`: the brief forbids full suites in this lane.
