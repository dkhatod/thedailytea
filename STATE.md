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
- `verify-changed BASE=9c079cb3b`: exit 0 green, static 12.0 s + tests 119.5 s, 149 passed,
  1 skipped, 0 failed (14 selected test files, run 20261218T033013-8649d4e7f9).
- `rederive.py` at FINAL clean commit `2386c9dc6`: every pin green, report unchanged, 4/4 walls
  re-read green (sabotage 60/60, proofs 17/17, scenarios 49, parity 76), stamps committed
  `6b8138977`.
- `tip_audit.py --require-tip`: 82/83, 0/4 walls STALE, tree clean; sole red is the lander's
  `evidence/suite_green.json` receipt (expected in a lane).
- `make log-lint`: own log green; repo-wide still exit 2 on 31 pre-existing red logs (27 on the
  old base), none ours.

## Next command / open question
- Final commit includes worklog §10/LOG rows; rerun `rederive.py` and `log-lint` own check after it,
  then leave branch clean for review. No merge/push.
