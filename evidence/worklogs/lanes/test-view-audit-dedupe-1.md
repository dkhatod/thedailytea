# test-view-audit-dedupe-1 — work log

**Wall clock:** 2026-12-20T18:37:20-05:00 → 2026-12-20T19:08:00-05:00   **Commands:** 30   **Guarded seconds:** ~420 s
**Tip at start:** 2b8bd7be0   **Tip at end:** local lane commits (not pushed)   **Files touched:** scripts/tests/test_view.py, worklog, derived pins

## LOG

```jsonl
{"t": "2026-12-20T18:37:20-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add /private/tmp/wt-testviewdedupe -b lane/test-view-audit-dedupe-1", "exit": 0, "why": "worktree at land tip 2b8bd7be0"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_view.py -q --durations=0", "exit": 0, "why": "baseline clean tree: 39 passed in 91.10s then 73.15s; corrupt node 33.85-42.34s; walls json node 14.02-19.18s; walls page 11.08-11.99s; walls clean 4.79-5.81s; walls rows 4.09-5.15s"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_view.py -q -p tdt_proc_count (baseline)", "exit": 0, "why": "baseline count: 240 proc.run; 12 audit subprocesses + 2 in-process audits = 14 real audit runs (corrupt 7, walls json 2 + in-process query, walls page 2, walls clean 1, walls rows 1)"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_view.py -q --durations=0 (refactored, matched temp worktree)", "exit": 0, "why": "after: 38 passed, 1 skipped (clean-page baseline skips until land-suite receipt makes suite_green match), 27.05s vs base 82.48s = -67.2% wall (-64.7% excluding the skipped body); corrupt 39.33s -> 10.22s; walls json 16.77s -> 4.89s (in-process query() audit only); walls capture setup 6.65s for 3 real subprocesses"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_view.py -q -p tdt_proc_count (refactored)", "exit": 0, "why": "after count: 212 proc.run; 8 audit subprocesses + 1 in-process audit = 9 real audit runs (not zero); clean tree: recorded view walls, tip_audit, view walls --json; corrupt worktree: 4 view walls mode exits + 1 tip_audit probe; 39/39 node ids identical to base"}
{"t": null, "stamp": "none", "cmd": "mutate scripts/view.py _walls_page trailing newline; pytest -k walls_page/walls_clean", "exit": 1, "why": "red-before/after identical: test_walls_page_is_tip_audit_page_byte_for_byte failed in both base and refactored test files (clean-page baseline skips on non-receipted tree in both)"}
{"t": null, "stamp": "none", "cmd": "mutate scripts/view.py _audit_code to return 0; pytest -k corrupt/every_mode", "exit": 1, "why": "red-before/after identical: 5 failed in both (4 walls mocked modes + corrupt-certificate node)"}
{"t": null, "stamp": "none", "cmd": "mutate scripts/view.py _walls_answer wall key to wall_x; pytest -k walls json + walls rows + corrupt", "exit": 1, "why": "red-before/after identical: 3 failed in both (json_is_valid_jsonl[walls], walls_rows_are_the_four_walls, corrupt-certificate node)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=2b8bd7be017d17e5448b6f3de091f15620a95011", "exit": 0, "why": "green: ruff/format/pyrefly, doc sweeps, context-map, sizes 0 over budget/ceiling, comments 0 unmarked added"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=test-view-audit-dedupe-1 BASE=2b8bd7be017d17e5448b6f3de091f15620a95011", "exit": 0, "why": "final lane-finish check"}
```

## 1. Where I started, and why there

Read the brief, AGENTS.md, the scout plan, test_view.py and its fixtures/helpers, then created the worktree from the land tip. The baseline test file reran real `scripts/tip_audit.py`/`scripts/view.py walls*` subprocesses per assertion: the corrupt-certificate test ran 7 real audits on one unchanged temp tree (tip_audit, four view modes, independent probe, duplicate view walls --json) and the clean-tree walls tests ran 6 more (plus two in-process `query()` audits).

## 2. The recon that paid, and the recon that did not

- Paid: timing each command standalone (tip_audit ~6 s, view walls ~6 s, view walls --json ~6 s, view census ~0.07 s, failures --json ~2.3 s) and timing head_tree worktree add (~1.1 s) — the cost was the 13-14 audit runs, not the fixture.
- Paid: checking that `_recorded_run` prints byte-identical stdout to plain `_run` (413 bytes for walls, 399 chars + 14 multi-byte middle dots) so the recorded run can serve both the import assertion and the byte/baseline assertions.
- Paid: reading `check_comments` (no new prose comments, docstrings stay), `check_sizes` (no recorded budget, 700 ceiling), `worklog_lint` rules, and sibling diffs (ci-playwright at base; receipt-scope touches land_check/land_scope/land_selection tests — no overlap).
- Did not pay: an early classifier that split argv on spaces and missed `scripts/view.py` tokens; re-counted by substring.

## 3. Decisions, and what decided them

- Share one real invocation per contracted command per unchanged tree via module-scoped fixtures returning NamedTuples (CensusBrief, CensusFull, CleanWalls): the recorded `view census` run doubles as the brief pair's view side plus import probe; `view census --full`/`explain --map` pair captured once; the recorded `view walls` capture serves both page parity, import assertion and clean-page baseline; `view walls --json` capture serves JSONL validation and `test_walls_rows_are_the_four_walls` (parsed real rows, same length/name assertions); `tip_audit.py` capture code serves the walls JSON want-code.
- Corrupt-certificate test: kept the cold `head_tree` and all four real `view walls` mode exits; merged tip_audit's exit code and the independent rows probe into one real subprocess (a spy records the real `run_checks` Audit, `tip_audit.main([])` supplies the exit code and rendered page); dropped only the duplicate `view walls --json` invocation by reusing the json-mode `Ran`.
- Concurrency: independent read-only real subprocesses on the same unchanged tree (3 clean captures; 5 cold-worktree runs) run in a ThreadPoolExecutor with `GIT_OPTIONAL_LOCKS=0` so concurrent `git status` cannot race the index lock. CPU work is unchanged; wall seconds drop. All real subprocesses stay real (no mocks in capture/corrupt paths).
- In-process `view.main` for pure refusals: unknown view and no-view/conflicting-flags now call `view.main` with capsys (argparse conflict raises SystemExit(2)); same exit-2/stdout/stderr assertions. Left empty-store/empty-row/mocked modes in-process as they already were.
- No new comments; added only docstrings and NamedTuple/fixture/helper types. No production file changed.

## 4. Dead ends, with their price

- A mutation of `_walls_page` by appending a trailing space/newline still skips `test_walls_clean_page_equals_the_recorded_baseline` because that test skips whenever the page is not the clean-tree read; on unlanded lanes `suite_green` is red anyway. The parity test catches byte drift in both base and refactored files; the clean-page size assertion is additionally guarded on receipted trees (land-suite).
- First mutation harness used `-p no:cacheprovider`, which reds with "Unknown config option: cache_dir" in this pyproject; dropped the flag. Also transient git lock (`MERGE_RR.lock`) on worktree add from concurrent repo activity; retried.
- Attempted in-process reload of the corrupt tree's tip_audit would fight module-level ROOT/stamps; kept a subprocess probe with cwd=tree (real tree modules), merging tip_audit exit + rows rather than mocking.

## 5. What I could not find

No way to prove the clean-page baseline assertion on a mutated tree without a fresh `land-suite` receipt: the test intentionally only asserts the pinned 413 B on a clean receipted tree. Mutation sensitivity of that exact assertion therefore rests on the parity test plus the land-suite clean read; not a second subprocess.

## 6. Where I waited

Waited on two background pytest runs (baseline 73-82 s, refactored 27-33 s) and the mutation matrix (~2 min) as they completed; no lock waits over 30 s beyond transient retries.

## 7. What I would delete, and what I would keep

Delete the duplicated per-test real wall audits in test_view.py; keep the explicit one-real-subprocess-per-contracted-command captures and the cold corrupt worktree (the only place the four real mode exits and the independent probe bytes are proved).

## 8. What I would tell the next lane, in three lines

1. Count real subprocess audit executions per file before touching anything (a pytest plugin spying `proc.run` is 20 lines; 240 total proc.run here included ~200 conftest git probes, only 12 were audits).
2. On one unchanged tree, capture each contracted command once in a module fixture and assert against the captured bytes; don't mock the audit away.
3. Independent real captures can run concurrently; set `GIT_OPTIONAL_LOCKS=0` so concurrent `git status` in one tree does not race.

## 9. Honest numbers

- Baseline: 39 passed, 91.10 s / 73.15 s / 74.48 s / 82.48 s across runs (host load varied); matched final pair 39 passed in 82.48 s vs after 38 passed + 1 skipped in 27.05 s = **-67.2% wall** (-64.7% like-for-like excluding the skipped body; the skipped test does no subprocess after the change).
- Audit executions: 14 → 9 real audit runs (12 → 8 subprocesses; 2 → 1 in-process `query()`; corrupt node 7 → 5 subprocesses: four mode exits + merged tip_audit/probe; corrupt node 39.33 s → 10.22 s).
- Node ids: 39/39 identical. Mutation matrix: 3 mutations, identical failing node sets before and after (1, 5, 3 failed).
- Not run: full suite (out of scope, per brief); `test_projection_census.py` not run (only the scoped gates listed for the lane).

## 10. Tools I did not use, and why

- `make cost`: `not_run` — no heavy suite started.
- `make verdict`: `not_run` — no merge/push.
- `make lanes`: `not_used` — single private worktree; siblings checked by git diff instead.
- `make explain`: `not_used` — read view.py, tip_audit.py, check_sizes.py and check_comments.py directly.

## Ambition and reframe

**Goal beyond the goal:** each view contract is proved by exactly one real subprocess per contracted command on an unchanged tree, so adding assertions never multiplies audit cost. **Reframe:** the cost was not one slow test but repeated proof of the same unchanged bytes (14 real audit runs to check 3 contracts + 4 exits + 1 baseline). **Friction:** `pytest -p no:cacheprovider` conflicts with the repo's pyproject `cache_dir` option (unknown config option, exit 4); omit that flag. Also the lake upload count (123 runs) hid that the corrupt node re-ran the same audit 7 times on one tree.
