# STATE — lane static-delta-current-side-1

Base at lane start = `origin/land/final5` @ `dc03238a2`; rebased onto the moved floor
`9c079cb3b` (land-74 landed 9 lanes). Branch `lane/static-delta-current-side-1`, worktree
`/tmp/wt-sdcs1`. No merge into land, no push; land-suite/verify-fast/verify-full never run.

## Done
- `scripts/static_delta_guard.py` (60 lines, budget 60) owns the measurement guard for both sides:
  `answered(code)` = code in (0, 1); `unmeasured(results)`; `refuse_unmeasured(side, results, ref)`
  prints `NOT-MEASURED` to stderr and returns 2. A tool exit 2 (or `None`) on either side is
  never PASS.
- `scripts/static_delta.py` (332 lines, budget 332, down from the 341/341 ceiling) calls the guard
  on the current side before the no-base branch and before any base worktree checkout, and on the
  base side after the probe; old single-side guard block removed.
- Tests: `scripts/tests/test_static_delta_base_env.py` gains a red-first current-side `--base`
  test (fake runner returns exit 2 on ROOT, 0 at base) and a no-base test; the summary test in
  `test_static_delta.py` uses real findings exit 1. Mutation removing the current guard made both
  tests red (restored clean). Base-side guard test stays green.
- Registration/rederive: budget row for `static_delta_guard.py`, census + projection quotes,
  `EXPECTED` 192->193, reachable live 340->341; guard module is a non-printer helper like
  `static_delta_env.py`, so no census class row is created (rederive exit 0).
- Real bare worktree without .venv exits 2 NOT-MEASURED, no PASS.

## Verified at merged tip (9c079cb3b)
- owning/pin tests: 54 passed (delta x3 + cli imports + write tree + size pins + projection census);
  projection census 10 passed after clean census re-derive.
- `check_sizes.py --changed 9c079cb3b`: exit 0, 0 over budget/ceiling (6 changed).
- `static_delta.py --base 9c079cb3b` real venv: exit 0 PASS, 0 introduced/pre-existing/fixed,
  tools exit 0 both sides.
- seam `harness.py check --fail-on-seam --base 9c079cb3b`: exit 0, no seam touches.
- `verify-changed BASE=9c079cb3b`: static green; rerun after census commit (see report).
- `rederive.py` at FINAL commit: in progress (report/stamps); then `tip-audit --require-tip`,
  `make log-lint`.

## Next command / open question
- Update worklog/STATE, commit, run `rederive.py` clean at final commit, commit any report/stamps,
  then `verify-changed`, `tip-audit --require-tip`, `log-lint`; leave the branch clean.
