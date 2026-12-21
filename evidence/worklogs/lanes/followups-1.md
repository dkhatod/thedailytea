# followups-1 — work log

**Wall clock:** 2026-12-16T08:50:43-05:00 → 09:36-05:00 (~46 min wall, ~25 min work; 10 min of
it lost to two gates the brief did not name)   **Commands:** the LOG below
**Tip at start:** `ec681a919`   **Tip at end:** see `git log -1`   **Files touched:** 7

## LOG

```jsonl
{"t": "2026-12-16T08:50:43-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T08:53:02-05:00", "stamp": "observed", "why": "git fetch origin; origin/land/final5 = ec681a919 (moved one merge past the brief's 5b03b700f; local land/final5 = dc0c02ae9 carried adoption-sample). Worktree reset to origin/land/final5."}
{"t": "2026-12-16T08:59:10-05:00", "stamp": "observed", "why": "red-before: pytest scripts/tests/test_complement_walk.py -q -> 2 failed (forced-added nested ignored file stayed {} ; deleted tracked .pyi raised FileNotFoundError from read_text)"}
{"t": "2026-12-16T09:02:41-05:00", "stamp": "observed", "why": "green after the ~10-line fix: pytest scripts/tests/test_complement_walk.py -q -> 2 passed; frozen map unchanged {'backend': 382, '.': 0, 'frontend': 0, 'plugins': 0}"}
{"t": "2026-12-16T09:09:55-05:00", "stamp": "observed", "why": "commit 04acff263; make tip-audit ARGS=--require-tip -> 60/60 pass, 0 of 4 walls STALE at 04acff263"}
{"t": "2026-12-16T09:21:00-05:00", "stamp": "observed", "why": "make verify-changed BASE=origin/land/final5 -> static red: test_primitive_duplication refuses a raw subprocess added under scripts/: my new test file. Converted it to harness.core.proc.run, and folded the tracked set into the existing git call with `ls-files -t` so suppression_ratchet's raw count stayed at its base 2."}
{"t": "2026-12-16T09:29:00-05:00", "stamp": "observed", "why": "test_projection_census red: the new STATE.md + worklog mention `tip-audit`, so the census's tip-audit consumer counts moved 36->38 (docs 1->2, records 2->3); regenerated evidence/projection/census.json and updated docs/projection-layer-design.md sec 6 (row + `80 + 74 + 38 + 43 = 235`)"}
{"t": "2026-12-16T09:34:00-05:00", "stamp": "observed", "why": "commit 7734095a6; parity set 60 passed 1 pre-existing base red (test_view.py type ignores); primitive_duplication 1 pre-existing base red (suppression_ratchet raw spawns, count unchanged); adoption 30 passed; ruff+format+pyrefly 0; check-sizes-changed 0 over budget"}
{"t": "2026-12-16T09:36:00-05:00", "stamp": "observed", "why": "make walls-refresh at 04acff263: 0 of 4 walls to re-read, nothing spent; re-read at the final tip"}
```

## 1. Where I started, and why there

The brief named `origin/land/final5` at `5b03b700f`. Fetched: `origin/land/final5` is `ec681a919`
(two merges later: adoption-sample + plateless-notice) and local `land/final5` sat one merge behind
at `dc0c02ae9`. Adoption-sample (`aaff21233`) had landed in between, so the base had to be
`origin/land/final5` — `evidence/adoption-sample/README.md` did not exist at `5b03b700f`.

## 2. The recon that paid, and the recon that did not

Paid: reading `scripts/tests/suppression_ratchet.py` whole (276 lines) — the two gaps are both in
`out_of_scope_type_ignores` + `_complement_paths`, one owner, so the fix stayed there (~10 lines).
Paid: measuring the adoption fixture against the `record_row` printf with one python one-liner —
`scripts/memguard.sh` writes **30** keys, the fixture carries 20, the absent 10 are the guard's own
capacity measurements (`bypass`, `wait_s`, `njobs`, `workers`, `children_peak`, `cpu_s`,
`load1_start`, `load1_end`, `nproc`, `nice`). The brief and the FOLLOWUPS row both said 28 keys;
the printf says 30 — the row's count was wrong, not the fixture's 20.
Did not pay: `git branch -a --contains aaff21233` / `git log --all --grep adoption-sample` — a
minute spent confirming the unmerged-looking README was actually in `origin/land/final5`.

## 3. Decisions, and what decided them

- **The fixture assertions went to a new sibling file, not `test_static_argv_parity.py`.**
  `scripts/check_sizes.py` scopes `scripts` at a 700-line ceiling and that file sits at 697 with no
  recorded budget in `scripts/size_budgets.json`, so it inherits 700: a 40-line git-repo fixture
  there would be OVER budget in the same diff (brief said "fixture assertion" without pricing the
  ceiling). `scripts/tests/test_complement_walk.py` (68 lines) is under the 50-line no-budget floor
  and keeps every existing parity probe where it was.
- **Wording, not keys, for the adoption README.** The 10 absent keys are the capacity guard's
  measurements; `make lake` / `make adoption` read none of them, and adding them would put invented
  numbers (`children_peak`, `cpu_s`, `wait_s`) in a file whose first line says **not a measurement**
  — a worse claim than the gap. So the README now names exactly 20 of 30 and says the fixture is
  not a capacity receipt.
- **A deleted tracked file is skipped, not raised.** It is a file git still lists and disk does not
  have; there is nothing to count, and the alternative (a clear exception) turns every mid-`git rm`
  worktree into a red on a test that has nothing to do with the deletion. The docstring says so.
- **One git call, tagged: `ls-files -z -t --cached --others --exclude-standard`.** `-t` prefixes
  each entry (`?` untracked other, upper-case for an index path), so the tracked set falls out of
  the call the walk already made — no second spawn, and `suppression_ratchet.py`'s raw
  `subprocess` count stays at its base 2 pending `lane/pin-collapse`.
- **The lane's own STATE/worklog made the projection census stale, so the census moved.**
  `evidence/projection/census.py` counts the files naming each page tool by `git grep -l`: this
  lane's STATE.md (docs bucket) and worklog (records bucket) both name `tip-audit`, so the
  tip-audit row moved 36 → 38 and `docs/projection-layer-design.md` §6's row and
  `80 + 74 + 38 + 43 = 235` moved with it. Expected churn of the declared-data census, not a
  defect; every lane that names a tool in its STATE.md will pay the same two lines.
- **The new test uses `harness.core.proc.run`, not `subprocess`.**
  `harness/tests/test_primitive_duplication.py` refuses a raw spawn added under `scripts/`; the
  house runner is one `sys.path.insert(0, str(ROOT))` and `from harness.core import proc` away.

## 4. Dead ends, with their price

- Running `uv run pyrefly check .` bare from a worktree: 2 471 errors from the gitignored
  `harness-local/` tree (~8 s). The gate's line carries `$(PYREFLY_EXCLUDES)`; read it with
  `make -n verify-static | grep "pyrefly check"` and run that line — 0 errors. ~10 s lost.
- The raw-spawn gate and the census drift were **not** in the brief: `make verify-changed` found
  the first (4 s), and the census test (which the brief lists as a neighbour that must pass)
  found the second once my committed worklog named `tip-audit`. ~10 min of the lane went to
  those two, both unavoidable once the worklog is committed.

## 5. What I could not find

No `# type: ignore` or `# pyrefly: ignore` row for `scripts/tests/test_view.py` in
`scripts/tests/pyrefly_suppressions.toml` — the base red `lane/pin-collapse` fixes; it is not mine
and did not land while this lane ran (`git log --all --grep pin-collapse`).

## 6. Where I waited

Only on `make walls-refresh` (the four wall reads at the final tip); everything else was under
25 s.

## 7. What I would delete, and what I would keep

Keep: the `tracked is None or relative not in tracked` clause — it is the one line that makes
git's own commit list the authority instead of a hard-coded dir list. Delete: the FOLLOWUPS row's
"28 row keys" count (measured 30) when the row is closed.

## 8. What I would tell the next lane, in three lines

1. `origin/land/final5` moves between the brief and the fetch — reset the worktree to it before
   reading any premise; `evidence/adoption-sample` only exists from `dc0c02ae9` on.
2. `test_static_argv_parity.py` is 3 lines from its 700 ceiling with no recorded budget; new
   parity fixtures go in a sibling file, and the sibling must use `harness.core.proc.run` (the raw
   `subprocess` gate counts every new file under `scripts/`).
3. Commit your STATE.md/worklog early and re-run `scripts/tests/test_projection_census.py`: naming
   `tip-audit` (or `explain`, `selftest`, `scorecard`) in them moves the census and §6 of
   `docs/projection-layer-design.md`. "pyrefly 0" means the `verify-static` line with
   `$(PYREFLY_EXCLUDES)`, never bare `uv run pyrefly check .`.

## 9. Estimates

- "~5 lines + a fixture assertion" (brief) was 10 lines + a 68-line test file + 2 census/doc
  numbers: **evidenced** — the git fixture cannot fit in the parity file's 3 spare lines.
- "28 row keys" (brief and FOLLOWUPS) is **30** by the `record_row` printf; **evidenced** by the
  one-liner in the LOG. Nothing else in the brief was wrong.

## 10. Pass 2 — blind review: the index rule was half-applied; rebase onto the green base

**The gap.** Pass 1 added the `git ls-files -t` tracked set to `out_of_scope_type_ignores` only;
`suppressions()` still walked `rglob` and skipped any `_UNREAD_DIRS` part. Red probe on the real
tree: `git add -f scripts/build/y.py` with `# pyrefly: ignore[arg-type]` -> `suppressions()`
returned `[]` for that file (total 693, y.py absent). **Fix:** `suppressions()` now reads
`_complement_paths(root)` like `out_of_scope_type_ignores` — same index rule, same
`tracked is None or relative not in tracked` clause, plus the `path.exists()` skip for a
tracked-but-deleted path. Green probe: y.py row present (`pyrefly`, `arg-type`, line 1), total
694. Fixture red-before: `test_complement_walk.py` 1 failed / 3 passed; green: 4 passed
(`test_a_forced_added_ignored_file_with_a_pyrefly_ignore_is_counted`,
`test_a_tracked_deleted_file_is_skipped_by_suppressions_without_traceback`). Untracked+ignored
stays excluded; frozen counts unchanged (no real tree change).

**The rebase.** `origin/land/final5` had moved from `ec681a919` to `45e0668f2` (pin-collapse:
census rederive command, `check_sizes` evidence scope, and the two base parity reds fixed —
`test_view.py` type ignores -> `cast`, raw `subprocess` -> `harness.core.proc.run`). Conflict
resolution kept upstream's `proc.run` spawn and its `text=False` call, added the `-t` tag and
tracked parse from this lane, and took upstream's census numbers to be re-derived by
`scripts/rederive.py` (the 36->38 tip-audit move is re-measured on the new base, not hand-kept).

**Adoption README 20 of 30 stands** (review confirmed; FOLLOWUPS "28" was the stale count).

**Checks on the rebased tip.** Parity trio (`test_static_argv_parity.py`,
`harness/tests/test_selftest.py`, `harness/tests/test_primitive_duplication.py`) 76 passed;
`test_complement_walk.py` 4 passed; neighbours (`test_projection_census.py`,
`test_reader_floor.py`, `test_check_sizes_delta.py`, `test_script_cli_imports.py`) 37 passed
(59 with parity, 41 with complement); adoption 30 passed; census re-derived 38 -> 40
(`docs/projection-layer-design.md` §6 sum 80 + 74 + 40 + 43 = 237) and green; ruff check 0;
format 0; pyrefly 0 errors (`--project-excludes 'harness-local/**' --project-excludes
'frontend/scripts/**'`); `check_sizes --changed origin/land/final5` 0 over budget; walls-refresh
0 of 4 stale; tip-audit `--require-tip` 60/60, 0 stale. The remaining base red is
`test_view.py::test_walls_clean_page_equals_the_recorded_baseline` (407 != 409), fixed by
unlanded `9a34bfdc`, untouched here.

## Pass 3 — the pin the lane left stale (16 Dec, ~12 min)

```jsonl
{"t": "2026-12-16T09:43:00-05:00", "stamp": "observed", "why": "red-before at c172d46e0: pytest scripts/tests/test_check_sizes_write.py -q -> 1 failed: PINNED_WRITTEN_50 51fd1bdb != 7e23f9f2 (test_complement_walk.py 116 lines, unrecorded)"}
{"t": "2026-12-16T09:45:00-05:00", "stamp": "observed", "why": "uv run python scripts/check_sizes.py --write scripts/tests/test_complement_walk.py -> 116 recorded; pins PINNED_WRITTEN_50 -> 7e23f9f2, PINNED_ROWS_50 -> ca503cfb; the test is green 5 passed. Whole-tree --write was tried first and rejected: it strips the 247 stale <50 rows, an unrelated 568-line diff"}
{"t": "2026-12-16T09:52:00-05:00", "stamp": "observed", "why": "commit d89e6319a; land/final5 unchanged at 45e0668f2 (no rebase); 41 passed over the four test files; ruff/format/pyrefly 0; check_sizes --changed land/final5 0 over budget"}
{"t": "2026-12-16T09:55:00-05:00", "stamp": "observed", "why": "make walls-refresh -> knob-proofs re-read green 42.9 s at d89e6319a; commit bc34c65f6; make tip-audit ARGS=--require-tip 60/60, 0 STALE"}
```

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
