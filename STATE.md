# STATE — lane static-delta-current-side-1

Base at lane start = `origin/land/final5` @ `dc03238a2`; land moved to `9c079cb3b` while the lane ran
(land-74 landed 9 lanes) — merge/rebase that tip before the final checks. Branch
`lane/static-delta-current-side-1`, worktree `/tmp/wt-sdcs1`. No merge into land, no push;
land-suite/verify-fast/verify-full never run.

## Done (pre-merge, uncommitted at first commit)
- `scripts/static_delta_guard.py` (60 lines) owns the measurement guard for both sides:
  `answered(code)` = code in (0, 1); `unmeasured(results)`; `refuse_unmeasured(side, results, ref)`
  prints `NOT-MEASURED` to stderr and returns 2. A tool exit 2 (or `None`) on either side is
  never PASS.
- `scripts/static_delta.py` (332 lines, budget lowered mechanically from 341) calls the guard on
  the current side before the no-base branch and before any base worktree checkout, and on the
  base side after the probe; old single-side guard block removed.
- Tests: `scripts/tests/test_static_delta_base_env.py` gains a red-first current-side `--base`
  test (fake runner returns exit 2 on ROOT, 0 at base) and a no-base test; the summary test in
  `test_static_delta.py` now uses real findings exit 1. Mutation removing the current guard made
  both new tests red, then restored.
- Registration/rederive: budget row for `static_delta_guard.py`, census + projection quotes,
  `EXPECTED` 190->191, reachable live 338->339; guard module is a non-printer helper like
  `static_delta_env.py`, so no census class row is created (rederive exit 0).

## Next command / open question
- Commit WIP + worklog/STATE, `git fetch origin`, merge or rebase `origin/land/final5` (9c079cb3b),
  resolve derived pins with `--ours` then rerun `rederive.py`.
- Final checks: own tests + mutation, `verify-changed BASE=<floor>`, `check_sizes --changed`,
  `static_delta --base <floor>`, seam gate, `rederive.py` at FINAL commit, `tip-audit --require-tip`,
  `make log-lint`.
