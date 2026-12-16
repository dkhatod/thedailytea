# STATE — lane/followups-1

**Base:** `ec681a919` (`origin/land/final5` when the worktree was cut; local `land/final5` was one
merge behind at `dc0c02ae9`, so the moved tip is the base). **HEAD:** see `git log -1`.
**Unpushed.**

**Next command:** nothing owed on the two fixes; run the walls refresh and audit on the final tip.

    make walls-refresh
    make tip-audit ARGS=--require-tip

**What changed.** Two recorded `FOLLOWUPS.md` rows (16 Dec) closed, both in the parity guard:

- `scripts/tests/suppression_ratchet.py`: `_complement_paths` returns `(paths, tracked)` — `-t`
  tags each `git ls-files -z` entry (`?` untracked, upper-case in the index) so the tracked set
  rides the call the walk already made, and `out_of_scope_type_ignores` applies the nested
  `_UNREAD_DIRS` skip only to a path git does not track (`git add -f backend/build/x.py` is
  counted); a tracked path with no file on disk (deleted, not `git rm`'d) is skipped before
  `read_text` instead of raising `FileNotFoundError`. Frozen map unchanged:
  `{".": 0, "backend": 382, "frontend": 0, "plugins": 0}`.
- `scripts/tests/test_complement_walk.py` (new, 68 lines — `test_static_argv_parity.py` sits at
  697 of a 700 ceiling with no recorded budget, so the two git-repo fixture assertions live in a
  sibling; it spawns through `harness.core.proc.run`, since a raw `subprocess` under `scripts/`
  reds `test_primitive_duplication`): forced-added nested ignored file counted; tracked-deleted
  file skipped; `.pyi` counted.
- `evidence/projection/census.json` + `docs/projection-layer-design.md` §6: this lane's STATE.md
  and worklog name `tip-audit`, so the tip-audit consumer row moved 36 → 38 (docs 1 → 2, records
  2 → 3) and the doc's row and `80 + 74 + 38 + 43 = 235` moved with it.
- `evidence/adoption-sample/README.md`: measured — the fixture carries 20 of `scripts/memguard.sh`'s
  **30** row keys (not 28: the `record_row` printf writes 30), the 10 capacity keys absent;
  wording now says which 20 and why, instead of "in the shape the guard writes".

**Open question:** none. Base `ec681a919` carries two pre-existing reds, both reproduced verbatim
at `ec681a919` in a detached worktree and untouched here: parity
`test_a_suppression_is_the_house_pattern_or_carries_a_reason` (2 `# type: ignore` in
`scripts/tests/test_view.py` with no row) and `test_no_file_under_scripts_gained_a_raw_runner`
(`scripts/tests/suppression_ratchet.py`, 2 spawns at base and 2 here) — both fixed on unlanded
`lane/pin-collapse`, which had not moved to land/final5 during this lane.
