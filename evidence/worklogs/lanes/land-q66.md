# land-q66 — landing `lane/verify-changed-parallel` onto `land/final5`

**Wall clock:** lane start ~05:32 → end at the merge (derived from commit times; no clock read at start)
**Commands:** the ordered log is the `## LOG` block below. **Guarded seconds:** 90 s owning tests +
~170 s walls refresh + land-suite (first red 320.1 s on stale docs/concepts.md; green 301.7 s at 1881 passed after the rebuild; the E501 comment fix in test_check_sizes_write_tree.py forced one receipt re-run).
**Tip at start:** `3ba49ad90` **Tip at end:** merge commit on `land/final5`
**Files touched:** 15 tracked in the rebased lane + 5 derived commits (`sizes`, `pins`, `report`,
`walls`, landing worklog/state)

## 1. Where I started, and why there

`git coworktree add -b lane/land-q66 /tmp/wt-lq66 origin/land/final5` at `3ba49ad90` (q65's merge
of `lane/ci-green-code`). Read the brief, `docs/harness/HEAD.md`, `HOWTO-report.md`,
`briefs/verify-changed-parallel.md`, `reviews/verify-changed-parallel.json` (0 blockers, 4
followups), `evidence/worklogs/lanes/land-q65.md`; skipped OptMem per the task.

`lane/verify-changed-parallel` @ `83a7078410a` is 11 commits past merge-base `8abaa7ce6`: the
selected path (`make tests FILES=…`) gets the land-suite workers knob (`worker_flags`,
`clamped_workers`, `-n <width> --dist loadfile -p no:randomly` from 2 files up), the tests split
(`tests_record.py`, `test_tests_cmd_parallel.py`), and the seven `sys.path` fixes for xdist
collection.

## 2. The recon that paid, and the recon that did not

- `git show --stat <each lane commit>` — named the 5 derived-only commits before the rebase, so
  each was resolved `--ours` and dropped empty in one step.
- `scripts/tests/test_projection_census.py` — the cheap derived detector: named all three §3 row
  drifts (land_check 550→583 + `tests` target, tests_cmd 287→277 and `receipts`→`—`, mem_profile
  `cost,tests`→`cost`) and the §6 tip-audit drift (82|26|4|13|39 → 83|26|4|13|40) in one 3 s run.
- `scripts/tests/test_check_sizes_write_tree.py` + `check_sizes.py --write` on the four named
  paths — re-recorded `tests_cmd 277`, `tests_record 64`, `test_tests_cmd_parallel 131`,
  `test_tool_inventory 170`; both >=50 hashes re-pinned.
- Recon that did not pay: reading the whole `worklog_log.py` to know the `## LOG` rule was ~1 min
  and could have been one `make log-lint` line.

## 3. Decisions, and what decided them

- **Both sides of every code/doc conflict kept**: `test_land_check.py` = HEAD's review-gate tests
  + the lane's 3 worker-flag tests; `land_check.py` docstring = HEAD's `--lane` paragraph + the
  lane's `worker_flags`/`clamped_workers` paragraph; `HOWTO-tooling.md` one paragraph carrying
  both the lane's selected-path sentence and HEAD's "**CI calls them**" sentence. Reversal: one
  file each, docstring/tests only.
- **Derived conflicts to base (`--ours`), re-derived at the tip**: `tip_stamps.json` (twice),
  `census.json`, `size_budgets.json`, `test_check_sizes_write_tree.py`. The lane's own tip
  `rederive`/`check_sizes` decided every number; nothing hand-quoted from the lane.
- **`STATE.md` took the lane's version during the rebase, then this landing's**: the docs on
  final5 keep the last lander's state; the lane's next-command prose named `make land-suite` as
  the lander's job.
- **Land-suite ONCE**: the worklog and STATE are committed before the single clean run so the
  receipt names the tree that will be merged; the receipt commit message carries the final
  passed/skipped/seconds/digest numbers (HOWTO-report: numbers live in the commit).

## 4. Dead ends, with their price

- **First `make land-suite` red at 320.1 s** on `scripts/tests/test_concepts.py::test_the_committed_ledger_is_not_stale`:
  `docs/concepts.md` was stale at the rebased tip (a derived file none of the census/sizes
  detectors named). Fixed forward with `scripts/concepts.py --write` (`1165 shared / 1449 single
  of 2614`), which staled parameter-proofs (41.5 s) and scenarios (4.2 s), both green; the clean
  suite was re-run after it. Lesson: `make concepts ARGS=--check` belongs in the derived sweep
  before the single suite.
- **`land-check` first pass red on static delta (ruff E501)** in my compressed comment in
  `scripts/tests/test_check_sizes_write_tree.py` (lines >100 chars); rewrapped to 49 lines / <=100
  chars, then the receipt re-ran on the final tree. Lesson: `static_delta --base` before a suite.
- One retried tool call (`ctx_execute` rejected an empty `code` argument) — ~5 s.

## 5. What I could not find

No live GitHub Actions run (same gap as the review and q65): PR #129 check states are read via
`gh pr view 129 --json statusCheckRollup`, not reproduced locally.

## 6. Where I waited

- walls refresh through `scripts/rederive.py`: sabotage 116.7 s · parameter-proofs 43.3 s ·
  scenarios 4.3 s · parity 7.8 s.
- owning tests through the new parallel `make tests FILES=…` path: 21 files, 271 passed, 1
  skipped, 90 s, peak 443 MB.
- `make land-suite` once and `make land-check BASE=3ba49ad90 LANE=verify-changed-parallel`.

## 7. What I would delete, and what I would keep

- **Delete**: derived-only lane commits that re-derive identically at the new base — they replay
  empty and cost a conflict each; a lander can drop them with `--skip`.
- **Keep**: `test_projection_census.py` as the first derived detector — one run named every §3/§6
  row the rebase moved.

## 8. What I would tell the next lane, in three lines

1. `lane/land-suite-parallel` @ `718f1c833cb` is next (reviewed 0 blockers — parallel `land-suite`
   argv + nightly `known_reds`), then `lane/land-train-pass2` @ `8b594c1a854`.
2. Adding a tracked worklog moves the census (tip-audit consumers 83|26|4|13|40 → +1 record/total,
   §6 sum +1) **and** stales sabotage (`census.json` is a wall input): run `rederive.py` after the
   worklog commit, before the single `land-suite`.
3. `scripts/verify_stages.py` / `test_verify_stages.py` budgets stay 147 / 175; `tests_cmd.py` is
   now 277 and `tests_record.py` 64 (both recorded).

## 9. Honest numbers

- Rebase: 11 lane commits -> 6 kept, 5 dropped empty; conflicts 8 files (3 kept-both, 5 derived);
  `git rebase --skip` dropped the empty derived picks (evidenced: rebased log).
- Owning tests: 21 files, 271 passed, 1 skipped, 0 failed, 90 s, peak 443 MB via
  `make tests FILES=…` (evidenced: tests_cmd summary line; the skip is test_view's clean-baseline
  skip while the suite receipt is stale).
- `verify-changed --plan --base 3ba49ad90`: 20 test files (evidenced: plan output).
- Parallel selected path proof (evidenced: `tests_cmd.child` print): `uv run python
  scripts/pytest_counts.py a.py b.py -q -n 2 --dist loadfile -p no:randomly` on laptop-shared
  (`-n 4` laptop-solo, `-n auto` ci), no flags for one file, `PARALLEL_FROM = 2`; knob `3`
  clamped to `2` on laptop-shared; `worker_flags("2")` = `('-n','2','--dist','loadfile','-p','no:randomly')`.
- Derived: census 95 in universe (land_check 583, tests_cmd 277/prints 8/ir [], mem_profile
  targets cost), EXPECTED 172, reachable live 304, tip-audit consumers 83|26|4|13|40, §3/§6 sum
  296 (evidenced: rederive output + census test).
- Walls: sabotage 47/47 BITE 116.7 s, parameter-proofs 17/17 43.3 s, scenarios 49 cases 4.3 s,
  parity 76 passed 7.8 s (evidenced: rederive output).
- Landing wall time from worktree add to merge: unevidenced (no clock read at start; derived from
  commit times ~05:32 → ~05:5x).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find` — not_used (the brief and review named every file and test)
- `make explain` — not_used (no red gate to explain; every red was named by its detector)
- `make cost` — not_used (the `make tests` line priced the cap; peak 443 MB vs 4000 MB cap)
- `make verdict` — not_run (landing gate is `land-check` + `tip-audit`)
- `make reds` — not_run (no unexplained red)
- `make lanes` — not_used (own worktree, lane branch checked out elsewhere)
- `make verify-fast` / `make verify-full` — not_run (never in a lane; `land-suite` is the wide gate)

## LOG

```jsonl
{"t": "~05:32", "stamp": "derived", "why": "lane start"}
{"t": "~05:33", "stamp": "derived", "cmd": "git rebase --onto origin/land/final5 8abaa7ce6 83a7078410a", "exit": 0, "why": "6 kept, 5 derived-only dropped"}
{"t": "~05:35", "stamp": "derived", "cmd": "python3 scripts/check_sizes.py --write scripts/tests_cmd.py scripts/tests_record.py scripts/tests/test_tests_cmd_parallel.py scripts/tests/test_tool_inventory.py", "exit": 0, "why": "record 277/64/131/170"}
{"t": "~05:36", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 95, EXPECTED 172, reachable 304"}
{"t": "~05:36", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after §3/§6 requote"}
{"t": "~05:38", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "report page re-derived"}
{"t": "~05:39", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "walls refreshed: sabotage/parameter-proofs/scenarios/parity green"}
{"t": "05:41", "stamp": "observed", "cmd": "make tests FILES=\"<21 owning test files>\" EXTRA='-q'", "exit": 0, "why": "271 passed, 1 skipped, 90 s, peak 443 MB"}
{"t": "05:42", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --plan --base 3ba49ad90", "exit": 0, "why": "plan"}
```
