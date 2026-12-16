# STATE — lane/followups-1

**Base:** `45e0668f2` (`origin/land/final5`, pin-collapse: the lane rebased onto the green base).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:** nothing owed; the walls refresh and audit ran on the rebased tip.

    make walls-refresh
    make tip-audit ARGS=--require-tip

**What changed.** Three recorded `FOLLOWUPS.md` rows (16 Dec) closed, all in the parity guard:

- `scripts/tests/suppression_ratchet.py`: `_complement_paths` returns `(paths, tracked)` — `-t`
  tags each `git ls-files -z` entry (`?` untracked, upper-case in the index) so the tracked set
  rides the call the walk already made. **Both** walks apply it: `out_of_scope_type_ignores`
  (pass 1) and `suppressions()` (pass 2, the blind review's half-closed gap) read a
  forced-added ignored file (`git add -f scripts/build/y.py` carrying
  `# pyrefly: ignore[arg-type]`) and skip a tracked path with no file on disk instead of raising
  `FileNotFoundError`. Untracked+ignored stays out of scope. Frozen map unchanged:
  `{".": 0, "backend": 382, "frontend": 0, "plugins": 0}`; suppression populations unchanged
  (`FLOOR_SUPPRESSIONS` 560/107).
- `scripts/tests/test_complement_walk.py`: git-repo fixtures — forced-added nested ignored file
  counted (`# type: ignore` and `# pyrefly: ignore`), tracked-deleted skipped without a traceback,
  untracked+ignored excluded, `.pyi` counted. Red-before: 1 failed / 3 passed; green: 4 passed.
- `evidence/adoption-sample/README.md`: measured — the fixture carries 20 of `scripts/memguard.sh`'s
  **30** row keys (not 28: the `record_row` printf writes 30; the FOLLOWUPS "28" was stale), the
  10 capacity keys absent; wording now says which 20 and why, instead of "in the shape the guard
  writes".

**Open question:** none. The two base reds on `ec681a919` (2 unregistered `# type: ignore` in
`scripts/tests/test_view.py:35,117`; raw `subprocess` in `suppression_ratchet.py`) are fixed on
`land/final5` `45e0668f2` and the lane is rebased on it. The **other base red still shows** after
the rebase: `scripts/tests/test_view.py::test_walls_clean_page_equals_the_recorded_baseline`
asserts the tip-audit page is the pinned `409 B` and reads `407` (24 other tests in that file
pass); it is waiting on `9a34bfdc` and this lane touches neither the page nor its baseline.

**Pass 3 (16 Dec).** The lane's own new `scripts/tests/test_complement_walk.py` (116 lines) crossed
the >=50-line write set with no recorded row, reddening
`test_check_sizes_write.py::test_a_write_dry_run_on_the_real_tree_raises_no_recorded_budget`
at `c172d46e0` (red-before proven). Fix: `check_sizes.py --write scripts/tests/test_complement_walk.py`
recorded it at 116; pins moved `PINNED_WRITTEN_50` `51fd1bdb…` → `7e23f9f2…` and `PINNED_ROWS_50`
`d34097cc…` → `ca503cfb…` (adding the row moves the recorded set too). Green 5 passed.
`land/final5` still at `45e0668f2` (no rebase needed); walls-refresh re-read knob-proofs at
`d89e6319a` (17 proved, 42.9 s); tip-audit 60/60. The `test_view.py` baseline red is untouched and
still waits on `lane/walls-baseline`.
