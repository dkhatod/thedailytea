# STATE — lane size-pins-rollback-1

**Status: complete on branch `lane/size-pins-rollback-1` (no merge, no push).**
Floor: origin/land/final5 @ `9c079cb3b`. Worktree: `/tmp/wt-spr1`.
Brief: harness-local/agent-workflow/briefs/size-pins-rollback-1.md.
Review: harness-local/agent-workflow/reviews/land-train-derive-budgets.json — **followup 3 closed**.
Worklog: `evidence/worklogs/lanes/size-pins-rollback-1.md` (## LOG + §10).

## The finding, and the misleading match
Followup 3 was **open** at the floor. `scripts/size_pins.py:186`'s `except SystemExit` is the
**pre-write** guard block; the **post-write** `except` (`:232`) caught only
`(OSError, RuntimeError, json.JSONDecodeError)`. `scripts/check_sizes.py:105` `lines()` raises
`SystemExit("size: cannot read ...")` on an unreadable measured file, reached from the verifying
`check_sizes.tracked_files(root=root)` at `size_pins.py:226` **inside** that try — so it escaped,
leaving `scripts/size_budgets.json` and `scripts/tests/test_check_sizes_write_tree.py` written
and exiting 1 instead of 2.

## What changed (commits on this branch)
- `8541fd94b` — `scripts/size_pins.py`: `SystemExit` added to the rollback's `except` and the
  reason goes through `_why(exc)` (`the verification exited 2` for a bare code, the exception's
  prose otherwise); `scripts/tests/test_size_pins.py`:
  `test_a_systemexit_in_the_verifying_pass_restores_both_files_and_exits_2`;
  `scripts/size_budgets.json`: the two hand-recorded raised rows
  (`scripts/size_pins.py` 253 → 261, `scripts/tests/test_size_pins.py` 339 → 378).
- `ebf6c13b5` — `scripts/tip_stamps.json`: parameter-proofs re-read at the fixed tree (rederive).
- this commit — the worklog (`evidence/worklogs/lanes/size-pins-rollback-1.md`) and this STATE.md.

## Red-first, and the mutation
- Red at `9c079cb3b`: `uv run python -m pytest scripts/tests/test_size_pins.py -q -k systemexit`
  → 1 failed — `SystemExit: size: cannot read .../backend/tests/probe.py: [Errno 13] Permission
  denied` raised from `scripts/check_sizes.py:105` (the files were left written).
- Green after the fix: 1 passed.
- Mutation (drop `SystemExit` from the tuple again): 1 failed; restored: 1 passed.
- The test blinds the measured file for the **verifying** pass only (`chmod 0`, with the
  `pytest.skip` guard from `scripts/tests/test_check_sizes.py:419`) — the raiser is the real
  `check_sizes.lines`, not a patched `proc.run` (which cannot raise at all).

## Checks at the final tree
- Owning tests: `uv run python -m pytest scripts/tests/test_size_pins.py
  scripts/tests/test_check_sizes_write_tree.py -q` → 13 passed in 9.11 s.
- `make verify-changed BASE=9c079cb3b` → green at `e7a03e111`: 4 of 893 test files selected (the two
  owning files plus the declared `test_projection_census.py` / `test_view.py` for the census move),
  static 11.5 s + tests 134.3 s = 147.7 s, exit 0, no error lines. (Earlier at `ebf6c13b5`, before
  the census commit: 2 files, 44.9 s.)
- `make verify-static-changed BASE=9c079cb3b` → green for 2 files; `make verify-static-delta
  BASE=9c079cb3b` → PASS, new 0 / pre-existing 0, 10 s.
- `scripts/check_sizes.py --changed 9c079cb3b` → 2 changed files, 0 over budget, 0 over ceiling;
  `scripts/size_pins.py --check` → exit 0.
- `uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b` → no seam touches, exit 0.
- `uv run python scripts/rederive.py` at `e7a03e111` → 11 s, done: every pin unchanged
  (`--check green`: size pins, adr index, concepts, census 100 in universe, projection quotes,
  EXPECTED 192, reachable 340, report page) and 0 of 4 wall(s) to re-read.
- `make flake-test FLAKE_ARGS='--files scripts/tests/test_size_pins.py --runs 10'` → 120/120
  node-runs, 0 unstable, 107 s.
- `uv run python scripts/tip_audit.py --require-tip` → 82/83 pass, 0 of 4 walls STALE; the one red
  is the suite receipt (the lander's — a lane cannot run `land-suite`).
- `make log-lint` → exit 2 on the floor: 31 of 145 tracked logs red, all 31 present at
  `9c079cb3b` (pre-existing); `size-pins-rollback-1.md` is not one of them.
- `make walls-refresh` → sabotage 60/60 guards bit (60 BITE), 60 files touched and restored,
  tree unchanged, 182.0 s, recorded at `86a89f1bb`.

**Final code commit: `e7a03e111`** — the commits after it carry rederive records and this STATE
only (never the size gate). Branch head at the time of writing: `92bcc4a1a` + this amend. Tree
clean, nothing pushed, nothing merged.

## Open question
None. `lane/land-train-derive-budgets` @ `5b0d5f305` is **not** an ancestor of the floor and was
not merged here (the brief's parenthetical was not this lane's instruction).
