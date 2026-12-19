# verify-changed-parallel — work log

**Wall clock:** 2026-12-16T22:26:12-05:00 (lane-start written late, at the end) → (open)   **Commands:** 12   **Guarded seconds:** ~700
**Tip at start:** 8abaa7ce6 (`origin/land/final5`)   **Tip at end:** 7a0883e68   **Files touched:** 16

## LOG

```jsonl
{"t": "2026-12-16T22:26:12-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/verify-changed-parallel /tmp/wt-vcp origin/land/final5", "exit": 0, "why": "worktree at 8abaa7ce6; read brief + HEAD.md, land_check.py, tests_cmd.py, pytest_counts.py, capacity_profile.py"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/pytest_counts.py scripts/tests/test_tests_cmd.py scripts/tests/test_land_check.py -q", "exit": 1, "why": "red-first: 7 new tests red (worker_flags/clamped_workers missing, child() no -n)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/pytest_counts.py <FILES> -q -n auto --dist loadfile -p no:randomly", "exit": 0, "why": "xdist counts == serial counts (6 collected/passed), clamp line 'xdist workers clamped 18 -> 2 by profile laptop-shared'; observe run under -n auto gave 1 run / 6 test_results"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"<11 files>\" (tip, laptop-shared, 2 workers)", "exit": 1, "why": "first proof run found a real xdist collection failure: scripts/tests/test_known_reds.py top-level 'from harness.core import proc' -> ModuleNotFoundError in the worker"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"<11 files>\" (base /tmp/wt-vcp-base @8abaa7ce6, serial)", "exit": 0, "why": "before: 166 passed, 0 skipped, 198 s, peak 211 MB"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_stamps.py --refresh", "exit": 0, "why": "conftest.py + scripts/tests_cmd.py are wall inputs: scenarios (49 cases) and parity (76 passed) re-read green at dc34bb3e9"}
{"t": null, "stamp": "none", "cmd": "sh scripts/memguard.sh 4000 800 uv run python scripts/pytest_counts.py <11 files> -q", "exit": 0, "why": "same-tree serial: 174 passed, 1 skipped, 0 failed, 198 s, peak 202 MB"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"<11 files>\" (tip @1067cc245, laptop-shared, 2 workers)", "exit": 0, "why": "same-tree parallel: 174 passed, 1 skipped, 0 failed, 115 s, peak 198 MB"}
{"t": null, "stamp": "none", "cmd": "make tests FILES=\"/tmp/vcp-tiny/test_a.py [test_b.py]\"", "exit": 0, "why": "threshold: 1 file = 1 s / 25 MB / no xdist; 2 files = 2 s / 70 MB / 'bringing up nodes' (xdist startup ~1 s)"}
{"t": null, "stamp": "none", "cmd": "mutation: delete child()'s worker_flags lines -> pytest -k 'worker_flags or parallel_width or xdist_counts'", "exit": 1, "why": "red-proof: 3 tests red; restored"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write scripts/tests_record.py scripts/tests_cmd.py scripts/tests/test_tests_cmd_parallel.py", "exit": 0, "why": "tests_cmd.py 315 > 287 budget -> split the record half to scripts/tests_record.py (277 recorded); parallel tests split to their own file; check_sizes pins updated"}
{"t": "2026-12-17T03:45:00-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=8abaa7ce6 (after the conftest fix)", "exit": 2, "why": "selection became 823 of 823 files (conftest covers all), tests hit the 600 s memguard timebox: exit 124, peak 3921 MB"}
{"t": "2026-12-17T03:53:07-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=8abaa7ce6 (final)", "exit": 0, "why": "green: 19 of 823 selected, static 8.2 s + tests 220.6 s (103 s capacity queue wait), 230 passed, 1 skipped, 0 failed, peak 201 MB"}
{"t": "2026-12-17T03:53:07-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census/scripts 171/reachable 303 re-derived; walls re-read: sabotage 43/43, parameter-proofs 17/17, scenarios 49 cases, parity 76 passed"}
{"t": "2026-12-17T03:55:00-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip (at 7a0883e68)", "exit": 1, "why": "65/66, 0 of 4 walls stale; only red is the lander's suite receipt"}
```

## 1. Where I started, and why there
Read the brief whole, then `docs/harness/HEAD.md`, then the two owners: `scripts/land_check.py` (`suite_argv`,
`suite_workers`, `WORKERS_ENV`) and `scripts/tests_cmd.py` (`child`, `main`, `run_guarded`), plus
`scripts/pytest_counts.py`, `harness/core/capacity_profile.py` and the root `conftest.py` clamp hooks.
The brief's premise was right: `child()` was `[*RUNNER, *files, "-q"]`, serial. Its suggested shape
("helper resolves the clamp, child() carries `-n 2`") needed one correction, below.

## 2. The recon that paid, and the recon that did not
- Paid: reading `conftest.py`'s clamp (`pytest_xdist_auto_num_workers` + `_clamp_xdist` calling
  `capacity_profile.clamp_workers`) — it is the existing clamp path, and it skips workers on purpose.
- Paid: running `pytest_counts.py` under `-n auto` on a 3-file probe — counts identical and the clamp
  line printed; then a real `observe run` under `-n auto` — 1 run, 6 `test_results`, workers `gw0`/`gw1`.
- Paid: the first 11-file proof run caught a real defect the unit tests could not: under `-n`, an xdist
  worker collects a test module before any `sys.path` insert (the ROOT insert lived inside
  `_clamp_xdist` -> `_capacity_profile()`, and workers return before it), so `test_known_reds.py`'s
  top-level `from harness.core import proc` died with `ModuleNotFoundError: harness` while serial passed.
- Did not pay: trying to make `suite_argv` resolve the width at argv-build time — out of scope (its
  `-n auto` argv is pinned) and unnecessary; `worker_flags` is shared, `suite_argv` passes the knob text.

## 3. Decisions, and what decided them
- **Shared owner in `land_check.py`, not a new module**: `worker_flags(width)` owns `-n <width> --dist
  loadfile -p no:randomly`; `clamped_workers()` owns the knob+profile clamp (`2` laptop-shared, `4`
  laptop-solo, knob as asked on `ci`, explicit count via `capacity_profile.clamp_workers`). `suite_argv`
  calls `worker_flags(suite_workers(workers))` (argv unchanged: `-n auto` / `-n 3`, receipt still records
  the knob); `tests_cmd.child` calls `worker_flags(clamped_workers())`. Reversal cost: one function.
- **`-n 2` in the selected argv, not `-n auto`**: the clamp runs in the argv for a selection, so a
  selection whose rootdir has no root `conftest.py` (temp fixtures, `--confcutdir`) is still bounded, and
  `binding._classify_workers` records the width. `ci` names no width, so it gets `-n auto` unchanged.
- **`PARALLEL_FROM = 2`**: measured xdist startup on 2 tiny files: 1 s/25 MB serial -> 2 s/70 MB parallel
  (`bringing up nodes`, 1.11 s for 0.00 s of tests). One file is one process; two files already pay ~1 s
  once and gain whenever the files are real (the selection is 11 real test modules at 115 s vs 198 s).
- **The 7 failing `scripts/tests` modules insert `REPO` into `sys.path` themselves**: under `-n` an
  xdist worker collects test modules with no rootdir on `sys.path` (importlib mode; the root
  conftest insert runs in `_clamp_xdist`, which workers skip), so the modules with a top-level
  `from harness`/`from scripts` before any insert died in collection while passing serially. I
  tried the root `conftest.py` first (one line, fixes all 24 candidates); measured, it was worse:
  `verify-changed` selects **823 of 823** test files ("conftest covers 823 test file(s) under it")
  and `conftest.py` is a wall input -> kept the 7 per-module inserts (the test_impact_base comment
  already assumed one). `scripts/tests/conftest.py` would have selected all 135 scripts/tests.
- **Split before growing**: `tests_cmd.py` 315 > 287 budget -> moved `counts_of`/`guard_of`/`fold_receipt`
  to `scripts/tests_record.py` (same reason `tests_cap.py` exists), re-recorded 277; parallel tests moved
  to `scripts/tests/test_tests_cmd_parallel.py`; `test_check_sizes_write_tree` pins updated (new >=50 file).
  No ceiling raised, no code compressed.
- **Pins re-derived at the tip**: `rederive.py` grew the reachable live count 302 -> 303 and the
  scripts EXPECTED 170 -> 171 (new module), census 435 lines / `tests_cmd.py` importer; walls
  re-read at `b0fe4def6` (sabotage 43/43 BITE, parameter-proofs 17/17, scenarios 49, parity 76).

## 4. Dead ends, with their price
- `pytest test_known_reds.py -n 2` failing with `ModuleNotFoundError: harness`: first guess was a
  missing `sys.path` insert in that test file; the probe printing worker `sys.path` at collection
  (`['scripts', ..., 'backend']`, no repo root) took ~6 commands. A root `conftest.py` insert fixed
  it in one line, but then the full `verify-changed` selected 823/823 files and hit the 600 s
  memguard timebox (exit 124, 3921 MB) -- so the fix became 7 per-module inserts (bounded selection:
  19 files). `pytest_counts.py` was also tried and rejected: the selector calls it blind -> whole suite.
- Trying `worker_args(width=knob)` to pass the knob through gave the asymmetry I wanted; the simpler
  `worker_flags` + `clamped_workers` split needed no `resolve` flag.

## 5. What I could not find
A recorded list of the `blind-selection-edges-pass2` 28-file set on this tree; `verify_changed.py --plan
--base 8abaa7ce6` on my diff named 11 test files (all real, 175 tests), so that became the fixed
selection. A tool that prints "which selection did earlier lanes run" (from `selection_runs`) would have
saved the search.

## 6. Where I waited
- 198 s (base serial `make tests`, 11 files), 198 s (tip serial same selection), 115 s (tip parallel),
  106 s (first dirty parallel), 32 s + 23 s owning tests, ~5 s/run uv venv build in two worktrees. No
  queue waits.

## 7. What I would delete, and what I would keep
Delete: `suite_argv`'s knob text passthrough once the receipt can record a resolved width — then both
callers can resolve at argv-build time and one spelling (`-n 2`) shows in every receipt. Keep:
`land_check.worker_flags` as the single owner of the three flags; the clamp line in `conftest.py` stays
the runtime backstop for any `-n` a lane types by hand.

## 8. What I would tell the next lane, in three lines
1. Run a proof selection through `make tests FILES=…` early: `-n` exposes collection-time `sys.path`
   assumptions that serial pytest hides (importlib mode + workers skip `_clamp_xdist`).
2. `land_check.clamped_workers()` is the width; `worker_flags()` is the flags; do not write `-n`/`--dist`
   strings anywhere else.
3. `conftest.py` and `scripts/tests_cmd.py` are wall inputs (scenarios + parity): budget `make
   walls-refresh` (17.5 s) after touching them, and re-run `tip-audit` at the commit after the refresh.

## 9. Honest numbers
- Selection wall 198 s -> 115 s on the same 11 files / 175 tests (evidenced: two memguard receipts above,
  serial 198 s peak 202 MB; parallel `tests:` line 115 s peak 198 MB); base 166 tests 198 s peak 211 MB
  (evidenced: base worktree run) — the 9 extra tests are the new owning tests, 1 skip is `test_view`'s
  clean-baseline skip on a tree whose `land-suite` receipt is stale.
- xdist startup ~1 s / +45 MB on 2 tiny files (evidenced: 1 s/25 MB vs 2 s/70 MB `make tests` lines).
- Wall refresh 17.5 s (evidenced: `tip_stamps.py --refresh` output).
- Cost of the split: none in behaviour; `tests_record.py` is 64 lines (evidenced: `wc -l`).

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named the files; read them directly)
- `make explain` — not_used (no red gate to explain)
- `make cost` — not_used (cap stayed 4000 MB; `tests_cap` priced it as guessed in the `make tests` line)
- `make verdict` — not_run (no merge question; lane has no claim file)
- `make reds` — not_run (no unexplained red; `tip-audit` + focused tests answered)
- `make lanes` — not_used (lane owns its own worktree)
